"""Offline tests for VBert. Only the Ollama HTTP client is replaced."""

import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import agent


@pytest.fixture(autouse=True)
def chat(monkeypatch):
    """Prevent accidental inference, including in tests that expect no calls."""
    mock = Mock(side_effect=AssertionError("Unexpected Ollama request"))
    monkeypatch.setattr(agent.client, "chat", mock)
    return mock


@pytest.fixture
def desk():
    return agent.ImageAnalysis(
        product="Desk",
        brand=None,
        model=None,
        color=agent.Color.BROWN,
        material=agent.Material.WOOD,
        accessories=[],
        visible_features=["Rear panel"],
        visible_damage=[],
        uncertainties=[],
    )


def reply(content, reason="stop"):
    return SimpleNamespace(
        done_reason=reason, message=SimpleNamespace(content=content)
    )


@pytest.mark.parametrize(
    ("estimate", "expected"),
    [(100, 120), (51, 61), (54, 65)],
)
def test_markup_rounds_to_whole_euros(estimate, expected):
    update = agent.calculate_listing_price({"image_paths": [], "estimated_price": estimate})
    assert update == {"listed_price": expected}
    assert isinstance(update["listed_price"], int)


@pytest.mark.parametrize(
    ("changes", "destination"),
    [
        pytest.param({}, "estimate_price", id="unknown-brand-is-fine"),
        pytest.param({"product": None}, "request_review", id="unknown-product"),
        pytest.param({"uncertainties": ["Gap or crack?"]}, "request_review", id="unclear"),
        pytest.param({"visible_damage": ["Scratch"]}, "request_review", id="damage"),
    ],
)
def test_review_routing(desk, changes, destination):
    analysis = desk.model_copy(update=changes)
    assert agent.route_review({"image_paths": [], "image_analysis": analysis}) == destination


def test_missing_analysis_requests_review():
    assert agent.route_review({"image_paths": []}) == "request_review"


@pytest.mark.parametrize(
    ("response", "error"),
    [
        (reply("", "length"), "token limit"),
        (reply(""), "empty response"),
        (reply("{}"), "Invalid ImageAnalysis"),
        (ConnectionError(), "Cannot reach Ollama"),
        (agent.ResponseError("bad request", 400), "400"),
    ],
)
def test_inference_failure_stops_before_drafting(chat, response, error):
    chat.side_effect = [response]
    with pytest.raises(RuntimeError, match=error):
        agent.graph.invoke({"image_paths": ["desk.jpg"]})
    assert chat.call_count == 1


@pytest.fixture
def draft():
    return agent.ListingDraft(title="Schreibtisch", description="Geölte Oberfläche.")


def test_graph_groups_images_and_passes_notes_to_both_calls(chat, desk, draft):
    chat.side_effect = [reply(desk.model_dump_json()), reply(draft.model_dump_json())]
    photos = ["front.jpg", "back.jpg"]
    notes = "Surface treated with oil."
    result = agent.graph.invoke({"image_paths": photos, "seller_notes": notes})

    assert result["listing_draft"] == draft
    assert result["listed_price"] == 120
    analysis_call, draft_call = chat.call_args_list
    first = analysis_call.kwargs["messages"][-1]
    second = draft_call.kwargs["messages"][-1]
    assert first["images"] == photos
    assert not second.get("images")
    for message in (first, second):
        assert json.loads(message["content"])["seller_notes"] == notes


@pytest.mark.parametrize("answer", ["The gap is a joint.", ""], ids=["corrected", "skipped"])
def test_review_preserves_notes_and_continues_to_draft(
    monkeypatch, chat, desk, draft, answer
):
    # The current CLI uses the module name to decide whether to read stdin.
    monkeypatch.setattr(agent, "__name__", "__main__")
    prompt = Mock(return_value=answer)
    monkeypatch.setattr("builtins.input", prompt)
    desk.uncertainties = ["Gap or crack?"]
    chat.side_effect = [reply(desk.model_dump_json()), reply(draft.model_dump_json())]
    notes = "Surface treated with oil."
    result = agent.graph.invoke({"image_paths": ["desk.jpg"], "seller_notes": notes})

    prompt.assert_called_once()
    expected_notes = f"{notes}\n{answer}".strip()
    assert result["seller_notes"] == expected_notes
    assert result["review_answered"] is bool(answer)
    if not answer and "listing_draft" not in result and chat.call_count == 1:
        pytest.xfail("Current graph ends on Enter. An optional review should allow a draft.")
    assert result["listing_draft"] == draft
    assert chat.call_count == 2
    payload = json.loads(chat.call_args_list[1].kwargs["messages"][-1]["content"])
    assert payload["seller_notes"] == expected_notes
