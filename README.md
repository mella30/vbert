# VBert — Marketplace Agent

VBert helps two household members turn photos of second-hand items into German listing drafts. It is a personal project for learning how to build, test and self-host a stateful LangGraph application.

**Current scope:** local article storage via FastAPI and a separate one-item CLI. Pricing is simulated. VBert has no marketplace connection and cannot publish listings, send messages or persist a review across CLI runs.

**Continuing development?** Read the [roadmap and handoff](ROADMAP.md) for the next task, decisions, open questions and deferred ideas. See [AGENTS.md](AGENTS.md) for the local tutoring workflow.

## Product vision

Upload a single item or several groups of photos from a phone. Close the app while VBert works. Later, review each thumbnail, resolve questions, adjust the suggested price and approve the draft independently. Prefer Vinted for clothing and Kleinanzeigen for other items, with an explicit seller override.

This is a private, non-commercial workflow for selling the household's own belongings. The seller controls condition claims, prices, external commitments and handover.

## Marketplace automation decision

VBert should research comparable listings and fill marketplace forms directly, so the seller does not have to collect examples or retype a draft. Start with a small, read-only Kleinanzeigen search using our own Playwright integration. Evaluate Vinted separately. Keep requests tied to actual items, reuse recent results and stop on access challenges. There is no continuous market scan.

The seller reviews the draft, price and target platform together. One explicit approval covers that version. Requested changes return it for revision and another review. No response leaves it pending.

Direct automation is a project decision with a known platform-terms risk. Private use and low volume do not establish platform permission. See [the research plan](ROADMAP.md#2-test-direct-marketplace-search) for scope and sources.

## Private home network

See [Mac deployment](deploy/README.md) for the Docker Compose service on a single
private IP with HTTPS and individual VBert accounts. The web service runs independently
of Ollama and LangGraph. Keep each Mac's data and credentials local to that Mac.

## Local development

Create a local account with `python accounts.py USERNAME` if needed. With the vbert environment active, run `python -m uvicorn api:app --reload` from the repository root.
Open [VBert](http://127.0.0.1:8000/) or [interactive API docs](http://127.0.0.1:8000/docs).
Try `GET /api/health` to check the web process. This does not start or check Ollama or LangGraph.
The FastAPI UI saves drafts through GET/POST /api/articles and PUT /api/articles/{id}.
Each login can only view and edit its own articles and photos. New articles need one to five photos and optional notes. Edit titles and prices later.
SQLite stores fields in data/vbert.db. Photos are JPEG copies in data/photos, resized to
at most 2560 pixels on the longest side with EXIF removed. Each input must be JPEG, PNG,
HEIC or WebP up to 20 MiB and 55 megapixels. Back up the entire data directory together.
Set VBERT_DATA_DIR to choose a different private directory outside frontend.
Sign in with a local VBert account before using the docs. Keep development on loopback. The standalone
[mobile demo](frontend/README.md) remains temporary. No automatic analysis runs on upload.

## What runs today

1. `analyze_image` sends the photos of **one item** and optional seller notes to a local Ollama server in one request. Pydantic validates the structured `ImageAnalysis`, including color and material enums.
2. `route_review` requests review for missing product identity, uncertainties or possible damage. In the CLI, a nonempty reply appends to the notes. Enter at this second prompt ends the run without a draft. When imported by the development server, this branch ends without console input.
3. `estimate_price` returns a fixed €100. `calculate_listing_price` adds 20% and rounds to whole euros. **€120 is a demo value**, independent of the item.
4. `generate_listing` combines seller notes and selected analysis fields in a second, text-only request. The CLI prints the resulting `ListingDraft` and the simulated price separately.

The graph uses a `TypedDict` for incremental state updates and Pydantic models for inference results. Validation checks structure and length. The seller still needs to check factual accuracy, language and condition. The model can invent details or ignore the requested language.

## Development setup

Use Python 3.12 and the Conda environment `vbert`. Install [Ollama](https://ollama.com/download) separately. The Python SDK communicates with the running server over HTTP.

For a fresh environment only:

```bash
conda env create -f env.yaml
conda activate vbert
```

[env.yaml](env.yaml) pins the main packages used in development, including pytest and the optional LangGraph CLI. It is not a full dependency lockfile.

From the repository root on macOS, start Ollama and wait for the local server to respond. Pull the model once:

```bash
conda activate vbert
open -a Ollama
curl http://localhost:11434/api/tags
ollama pull qwen3-vl:2b-instruct
```

Put private test photos in the Git-ignored `test_img/` directory. Edit `initial_state["image_paths"]` in `main()` in [agent.py](agent.py) to match the files. The example uses three local JPEGs that are not distributed with the project.

```bash
python agent.py
```

Press Enter at the first prompt to omit initial notes. To test seller corrections, describe a detail that is invisible in a photo, such as a surface treatment. Confirm that the draft preserves it. Run from the repository root because the example photo paths are relative.

## Offline tests

From the project root in the `vbert` environment, run the suite:

```bash
python -m pytest -q -rx
```

[tests/test_agent.py](tests/test_agent.py) tests routing and pricing directly, then exercises the compiled graph with scripted Ollama responses. No running server, photos or credentials are required. The skipped-review test documents a pending behavior change with `xfail`. Evaluate actual model quality separately with private photos and known seller facts.

## Runtime and debugging

- [agent.py](agent.py) defines the graph, model client and CLI. `ask_ollama` uses `qwen3-vl:2b-instruct`, an 8,192-token context and temperature 0.2. The endpoint and model are currently hard-coded.
- [Image analysis](prompts/analyze_image.txt) and [draft generation](prompts/generate_listing.txt) have separate prompts. Seller corrections take precedence over visual guesses in the draft instructions.
- Use `ollama ps` during inference to inspect model placement and context. Images share the context budget with generation. For a length error, try fewer or smaller images of the same item.
- To debug in VS Code, choose the `vbert` interpreter and run `agent.py` with the Python debugger in the integrated terminal.

For the optional development API, [langgraph.json](langgraph.json) exposes `agent.py:graph` as `marketplace`. Create a local `.env.langgraph` file for this configuration if missing. It may be empty for local development.

```bash
langgraph dev --no-browser
```

The server normally listens on `http://127.0.0.1:2024`. Studio provides a graphical development and debugging interface; it is not the final product UI. See the [LangGraph Studio guide](https://docs.langchain.com/oss/python/langgraph/studio) for current connection and account requirements.

If a LangSmith API key is needed, store it in a local, Git-ignored `.env.langgraph` file. Do not commit credentials. Keep cloud tracing disabled by default.

## Development philosophy

This project prioritizes understanding over implementation speed. Build one small, testable increment at a time. The human developer writes the code and executes commands; the coding assistant explains, provides focused examples and reviews the results. See [AGENTS.md](AGENTS.md) for the collaboration rules.

Use [DanielWTE/ebay-kleinanzeigen-api](https://github.com/DanielWTE/ebay-kleinanzeigen-api) and its [hosted API](https://kleinanzeigen-agent.de/) only to compare behavior, such as search results for the same query. VBert implements its own integration. Development and tests require no key for that service.
