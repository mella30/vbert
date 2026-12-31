# Marketplace Agent

A personal learning project for building a stateful, LLM-powered sales assistant for second-hand items. The goal is to reduce the effort of selling our household items on Kleinanzeigen while learning how to design, implement, test and deploy an agentic system from scratch.

This is a private project for two household members, not a commercial or mass-listing service.

## Product vision

- Upload photos from a phone, select the seller and location, and choose pickup, shipping or both.
- Identify the item and its relevant attributes, ask clarifying questions, and research comparable prices using permitted sources.
- Suggest a price and generate an accurate listing for review.
- Manage inquiries, propose responses and negotiate within seller-defined limits.
- Coordinate pickup or shipping, notify the seller of required actions, and track the sale.
- Monitor listing expiry and use the platform's regular renewal functionality where applicable.
- Create a new, optimized listing if an item didn't sell after the regular renewal period. 

The seller remains responsible for confirming condition, pricing and other commitments as appropriate, as well as physically handing over or shipping items.

## Development setup

The current local setup uses Python 3.12 and an existing Conda environment called `agents`.

```bash
conda activate agents
python --version
python agent.py
```

If creating a fresh environment, install the initial dependencies:

```bash
conda create -n agents python=3.12
conda activate agents
python -m pip install langgraph "langgraph-cli[inmem]"
```

The next milestone is to configure the development Agent Server and inspect the graph in LangSmith Studio.

Once `langgraph.json` is in place:

```bash
langgraph dev
```

The server normally listens on `http://127.0.0.1:2024`. Studio provides a graphical development and debugging interface; it is not the final product UI. See the [LangGraph Studio guide](https://docs.langchain.com/oss/python/langgraph/studio) for current connection and account requirements.

If a LangSmith API key is needed, store it in a local, Git-ignored `.env` file. Do not commit credentials. Keep cloud tracing disabled by default.

## Proposed technical direction

| Component | Technology / status |
|---|---|
| Development | VS Code, Codex as a tutor, Git |
| Language | Python 3.12 |
| Environment | Conda for now; uv may be considered later |
| Workflow orchestration | Open-source LangGraph |
| Development visualization | LangSmith Studio, optional |
| LLM | Existing locally hosted Qwen, via its API; exact model and runtime to be confirmed |
| Persistence | SQLite (initial proposal); distinguish workflow checkpoints from domain data |
| Marketplace integration | Open question; modular adapter, possible permitted browser automation with Playwright, email-based intake |
| User interface | Mobile-friendly web application; Streamlit is an initial candidate |
| Deployment | Docker Compose on a household server |
| Testing | pytest (planned) |

We plan to self-host the application and agent runtime without depending on a paid LangSmith production deployment. Model inference remains a separate service. Architecture decisions should remain lightweight and reversible until validated.

## Roadmap

- [x] Install LangGraph and run a minimal graph.
- [ ] Configure the local Agent Server and inspect a run in Studio.
- [ ] Investigate marketplace integration feasibility early, before committing to a large implementation.
- [ ] Set up a reproducible Docker Compose development environment.
- [ ] Connect to the existing Qwen model and evaluate its text, image and tool-use capabilities.
- [ ] Implement a photo-to-listing-draft workflow using real data and human review.
- [ ] Add persistent article and workflow state.
- [ ] Develop a mobile-friendly interface.
- [ ] Add inquiry handling, bounded negotiation, pickup/shipping coordination and expiry monitoring as supported by permitted integrations.

## Development philosophy

This project prioritizes understanding over implementation speed. Build one small, testable increment at a time. The human developer writes the code and executes commands; the coding assistant explains, provides focused examples and reviews the results. See [AGENTS.md](AGENTS.md) for the collaboration rules.

The public [DanielWTE/ebay-kleinanzeigen-api](https://github.com/DanielWTE/ebay-kleinanzeigen-api) repository is a possible fallback reference, not a dependency, template or implementation to copy. Its compatibility and scope are not assumed.
