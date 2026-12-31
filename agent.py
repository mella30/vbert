from typing import TypedDict
from langgraph.graph import StateGraph, START, END


class ArticleState(TypedDict):
    product: str
    price: int


def estimate_price(state: ArticleState):
    return {"price": 50}


builder = StateGraph(ArticleState)
builder.add_node("estimate_price", estimate_price)
builder.add_edge(START, "estimate_price")
builder.add_edge("estimate_price", END)

graph = builder.compile()

print(graph.invoke({"product": "Snowboard"}))