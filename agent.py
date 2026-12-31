import json
from enum import StrEnum
from pathlib import Path
from pydantic import BaseModel, Field, ValidationError
from typing import TypedDict, NotRequired, Literal
from langgraph.graph import StateGraph, START, END
from ollama import Client, ResponseError

client = Client(host="http://localhost:11434")
PROMPTS = Path(__file__).parent / "prompts"

# state definition
class Color(StrEnum):
    BLACK = "black"
    WHITE = "white"
    GRAY = "gray"
    BROWN = "brown"
    BEIGE = "beige"
    RED = "red"
    ORANGE = "orange"
    YELLOW = "yellow"
    GREEN = "green"
    BLUE = "blue"
    PURPLE = "purple"
    PINK = "pink"
    MULTICOLOR = "multicolor"
    OTHER = "other"


class Material(StrEnum):
    WOOD = "wood"
    PLASTIC = "plastic"
    METAL = "metal"
    GLASS = "glass"
    TEXTILE = "textile"
    LEATHER = "leather"
    PAPER = "paper"
    CERAMIC = "ceramic"
    STONE = "stone"
    RUBBER = "rubber"
    OTHER = "other"


class ImageAnalysis(BaseModel):
    product: str | None
    brand: str | None
    model: str | None
    color: Color | None
    material: Material | None
    accessories: list[str]
    visible_features: list[str]
    visible_damage: list[str]
    uncertainties: list[str]

class ListingDraft(BaseModel):
    title: str = Field(min_length=1, max_length=70)
    description: str = Field(min_length=1, max_length=350)


class ArticleState(TypedDict):
    image_paths: list[str]  # list of images to analyze
    seller_notes: NotRequired[str]
    image_analysis: NotRequired[ImageAnalysis]
    estimated_price: NotRequired[int]
    listed_price: NotRequired[int]
    review_answered: NotRequired[bool]
    listing_draft: NotRequired[ListingDraft]


def ask_ollama[T: BaseModel](
    prompt_file: str, data: dict, schema: type[T], images: list[str] | None = None
) -> T:
    prompt = (PROMPTS / prompt_file).read_text(encoding="utf-8")
    try:
        response = client.chat(
            model="qwen3-vl:2b-instruct",
            messages=[
                {"role": "system", "content": prompt},
                {"role": "user", "content": json.dumps(data, ensure_ascii=False),
                 "images": images or []},
            ],
            format=schema.model_json_schema(),
            options={"num_ctx": 8192, "temperature": 0.2},
        )
    except ConnectionError as exc:
        raise RuntimeError("Cannot reach Ollama. Is the server running?") from exc
    except ResponseError as exc:
        raise RuntimeError(f"Ollama error {exc.status_code}: {exc.error}") from exc

    if response.done_reason == "length":
        raise RuntimeError(f"{prompt_file}: Ollama reached its token limit.")
    if not response.message.content:
        raise RuntimeError(f"{prompt_file}: empty response from Ollama.")
    try:
        return schema.model_validate_json(response.message.content)
    except ValidationError as exc:
        raise RuntimeError(f"Invalid {schema.__name__} response from Ollama.") from exc

# node definitions
def analyze_image(state: ArticleState):
    image_analysis = ask_ollama(
        "analyze_image.txt",
        {"seller_notes": state.get("seller_notes", "")},
        ImageAnalysis,
        images=state["image_paths"],
    )
    return {"image_analysis": image_analysis}


def generate_listing(state: ArticleState):
    # Keep speculation and background details out of the copywriting prompt.
    analysis = state["image_analysis"]
    notes = state.get("seller_notes", "").strip()
    facts = analysis.model_dump(
        mode="json",
        include={"product", "brand", "model", "color", "material", "visible_damage"},
        exclude_none=True,
    )
    facts["visible_features"] = analysis.visible_features[:3]
    draft = ask_ollama(
        "generate_listing.txt",
        {
            "seller_notes": notes,
            "image_analysis": facts,
        },
        ListingDraft,
    )
    return {"listing_draft": draft}
        

def estimate_price(state: ArticleState):
    return {"estimated_price": 100}  # Placeholder for actual price estimation logic

def calculate_listing_price(state: ArticleState):
    # 20% markup on the estimated price for listing
    # rounds to full euro and returns integer
    return {"listed_price": round(state["estimated_price"] * 1.2)} # Placeholder for actual listing price calculation logic

def route_review(state: ArticleState) -> Literal["request_review", "estimate_price"]:
    image_results = state.get("image_analysis")

    if (
        image_results is None
        or image_results.product is None
        or image_results.uncertainties
        or image_results.visible_damage
    ):
        return "request_review"

    return "estimate_price"

def request_review(state: ArticleState):
    if __name__ != "__main__":
        return {"review_answered": False}
    analysis = state.get("image_analysis")
    print("\nSeller review required")
    if analysis is None:
        print("No image analysis available. What are you selling?")
    else:
        print(f"Product: {analysis.product or 'Unknown'}")
        if not analysis.product:
            print("What are you selling?")
        for item in analysis.uncertainties:
            print(f"- Unclear: {item}")
        for item in analysis.visible_damage:
            print(f"- Possible damage: {item}")

    previous_notes = state.get("seller_notes", "")
    if previous_notes:
        print(f"Existing notes: {previous_notes}")

    try:
        notes = input("Add corrections or confirm findings (Enter to stop): ").strip()
    except EOFError:
        return {"review_answered": False}
    if not notes:
        return {"review_answered": False}
    return {
        "seller_notes": f"{previous_notes}\n{notes}".strip(),
        "review_answered": True,
    }

# graph definition
builder = StateGraph(ArticleState)
builder.add_node("estimate_price", estimate_price)
builder.add_node("calculate_listing_price", calculate_listing_price)
builder.add_node("analyze_image", analyze_image)
builder.add_node("request_review", request_review)
builder.add_node("generate_listing", generate_listing)
# graph flow definition
builder.add_edge(START, "analyze_image")
builder.add_conditional_edges(
    "analyze_image",  # condition node
    route_review,  # condition function
    # langgraph uses return values of the condition function to identify next node
)
builder.add_conditional_edges(
    "request_review",
    lambda state: state["review_answered"],
    {True: "estimate_price", False: END},
)
builder.add_edge("estimate_price", "calculate_listing_price")
builder.add_edge("calculate_listing_price", "generate_listing")
builder.add_edge("generate_listing", END)

graph = builder.compile()


def main():
    initial_state: ArticleState = {"image_paths": [
                    "./test_img/IMG_2464.jpeg",
                    "./test_img/IMG_2465.jpeg",
                    "./test_img/IMG_2466.jpeg",
                ]}
    notes = input("Initial seller notes (optional): ").strip()
    if notes:
        initial_state["seller_notes"] = notes
    final_state: ArticleState = graph.invoke(initial_state)
    if draft := final_state.get("listing_draft"):
        print(f"\n{draft.title}\n\n{draft.description}")
        print(f"\nSimulated price: {final_state['listed_price']} EUR")
    else:
        print("Review pending. No draft generated.")

if __name__ == "__main__":
    main()
