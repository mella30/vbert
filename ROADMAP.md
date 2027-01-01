# VBert roadmap and session handoff

Start with [the current CLI and setup](README.md). Check the code before resuming. Keep this file as the single list of planned work. When a step is verified, tick it, update the README for any new behavior and move the next action forward.

## Resume here

**Next action — optional review.** Baseline verified by the developer with 15 passed and 1 expected failure. Make the skipped-review case pass for an identifiable item, then remove its expected-failure branch. Keep unanswered questions visible and unconfirmed damage out of factual claims. Continue with step 1. Keep the current CLI and simulated price.

**Target experience.** A seller can upload one item or ten independent groups of one to five photos, add optional notes, leave the app and return to thumbnail cards with questions, price suggestions and drafts. One item waiting for input must never block the others.

**Working agreement.** One small runnable change at a time. Explain in German, keep code and project documentation in English. Tutor by default, implement explicitly requested changes only. The developer wants to implement tools, checkpoints, interrupts and resume logic herself, with guidance. Offer more hands-on implementation help when building the UI.

## Baseline

- [x] Run a typed LangGraph workflow locally and configure the optional development server.
- [x] Analyze multiple photos of one item with Ollama and validate structured output with Pydantic.
- [x] Collect optional notes, route uncertain items to CLI review and generate a draft after a reply.
- [x] Separate the simulated price from the generated text. Handle connection failures, API errors, truncated output and invalid responses.

Known limitations: reviews cannot resume after exit, any nonempty reply advances the CLI, the model can hallucinate, and the €100 estimate plus 20% markup is a placeholder. No automated marketplace access or live pricing exists yet.

## Implementation sequence

### 1. Optional clarification, category and marketplace selection

- [ ] Allow a private draft without seller input. Preserve unanswered questions separately. If even the product is unknown, keep an incomplete item instead of inventing facts. Skipping never authorizes publication.
- [ ] Add `ProductCategory` to `ImageAnalysis` in the same model call. Begin with clothing, furniture, electronics, sports, household and other. Allow category corrections.
- [ ] Let the image analysis suggest an optional marketplace without asking at upload. Suggest Vinted for clothing and Kleinanzeigen for known non-clothing categories. Leave ambiguous items unassigned. No mandatory default or special rule for shoes.
- [ ] Review the proposed marketplace together with the draft and price at final approval.

Verify with pytest using local fixtures: jacket → Vinted suggestion, desk → Kleinanzeigen suggestion, unknown → unassigned, no marketplace input at upload. No extra inference or network requests.

### 2. Test direct marketplace search

**Decision recorded.** Build a small first-party implementation for household use. Start with Playwright and Chromium on Kleinanzeigen. Compare Vinted separately. The [reference project](https://github.com/DanielWTE/ebay-kleinanzeigen-api) and its [hosted service](https://kleinanzeigen-agent.de/) are optional behavioral references only. No subscription, test key or third-party search provider is a prerequisite.

- [ ] Try one read-only search for a real household item. Compare returned titles, asking prices, currency, location and links with the visible results. Identify missing or misleading prices.
- [ ] Limit searches to the item being evaluated, run one at a time and cache repeated queries. Stop on access restrictions, challenges or rate limits. Keep publication and messaging out of this experiment.
- [ ] If useful, compare the same query with the hosted service and record differences in coverage, ordering and freshness. Keep secrets and personal data out of fixtures.

Known risk: [Kleinanzeigen](https://themen.kleinanzeigen.de/nutzungsbedingungen/) requires written consent for automated collection. [Vinted](https://www.vinted.de/terms-and-conditions) restricts external automation. The reference provider [disclaims authorization](https://kleinanzeigen-agent.de/agb). This risk is recorded once for the current scope. Revisit it if the scope, terms or access conditions change.

Verify that each usable result has a price and traceable URL. If access fails or evidence is insufficient, keep the draft usable and report that no estimate is available.

### 3. Retrieve comparable listings automatically

- [ ] Build search queries from confirmed product details and seller corrections. Use a replaceable search function. Consider LLM tool selection only when the query needs refinement.
- [ ] Return structured comparable items with title, URL, source, retrieval date, price, currency, condition and location where available. Treat retrieved content as untrusted data.
- [ ] Deduplicate listings and exclude mismatched items, accessories and bundles. Keep rejection reasons. Use fixtures for tests only. Sellers should never have to collect comparison listings themselves.

Verify that the search returns traceable results. Test unavailable sources and empty results independently using mocks.

### 4. Price recommendation and approval

- [ ] Separate asking prices from verified sale prices. Compute a range and median in Python. Show sample size, evidence and uncertainty. Abstain when comparisons are insufficient.
- [ ] Distinguish estimated value, proposed asking price, approved price and private negotiation floor. Revisit the demo markup and rounding. Keep the floor out of public drafts.
- [ ] Let the seller edit the price alongside the draft. One final decision covers the current listing, price and target platform together. No separate price confirmation.

Verify with tests for sparse data, outliers, duplicate listings, seller overrides, price bounds and blocked publication without approval.

### 5. Persist each workflow and pause for human review

- [ ] Use a stable article ID and one LangGraph `thread_id` per item. Evaluate SQLite first. Keep durable article records, images and approvals distinct from workflow checkpoints.
- [ ] Replace blocking console input in the review node with [interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts) and a persistent [checkpointer](https://docs.langchain.com/oss/python/langgraph/persistence). Resume the same thread with the seller's reply.
- [ ] Keep expensive inference in a previous node. The interrupted node starts again on resume. Make external writes idempotent and preserve unresolved conflicts for review.

Verify by stopping the process during review and resuming after restart without rerunning completed image analysis or duplicating actions.

### 6. Background processing and batches

- [ ] Persist one queued job per article. Track queued, processing, needs input, ready for review, approved and failed states independently. Release the worker when a job pauses.
- [ ] Introduce a configurable worker concurrency limit, proposed `WORKER_CONCURRENCY=1` on both the M1 laptop and the household Mac mini. Increase only after measuring memory and latency. This limits simultaneous article jobs, independently of photo count.
- [ ] Retry transient failures with bounds. Surface invalid inputs and context overflow directly. Support retrying one failed item without repeating a batch.

Verify with ten groups of photos, one pending question and one failed job. All remaining jobs finish after the client disconnects. Test duplicate submissions and restart recovery.

### 7. Prepare and publish approved listings

- [ ] Map common article data to platform-specific categories, fields, photos and shipping options. Keep integrations replaceable. Validate the final payload against seller rules.
- [ ] Populate the marketplace form from the draft and preview the result. Publish only the exact version explicitly approved with its price and platform. A request for changes returns the item to revision and then to final review. No response leaves it pending. Invalidate stale approval after edits.

Verify that retries cannot publish twice. Keep a manual handoff where publishing is unsupported.

### 8. Household deployment

- [ ] Confirm the exact model tag, vision support, endpoint and access controls on the existing Ollama server. Configure host and model externally. Keep inference separate from the application.
- [x] Serve the in-memory mobile preview, health endpoint and interactive docs with FastAPI.
- [x] Store article fields in SQLite and photos on disk through FastAPI.
- [x] Add a Compose service for the web app with a host data directory, local TLS and individual logins. Keep DNS and DHCP changes optional.
- [x] Isolate drafts and photos per signed-in VBert user.
- [ ] Bind future marketplace sessions to the owning user. Never fall back to another seller's account.
- [ ] Verify on both iPhones. Test restarting with uploads, jobs and checkpoints. Keep secrets out of Git and cloud tracing off by default.
- [ ] Later, automate deployment of tested releases to the Mac mini. Keep the production database and photos on the mini and use separate test data on the development Mac. Verify that updates preserve production data and allow rollback.

Verify one end-to-end draft against the target model and a restart with pending work. No paid hosted runtime is required by design.

### 9. Mobile web app

- [ ] Support phone uploads grouped by item, seller and location, pickup or shipping, initial notes and automatic marketplace suggestion after upload.
- [ ] Show thumbnails, status, questions, evidence and editable price suggestions. Allow individual review and explicit bulk approval of selected drafts. Keep incomplete items separate.

Verify that a seller can close the app immediately after upload, reopen it later and review completed items in any order.

### 10. Post-listing workflows

- [ ] Evaluate supported inquiry channels, including email. Draft replies and enforce negotiation limits in Python. Escalate sensitive information, pickup arrangements and commitments.
- [ ] Track sale status and expiry, notify the seller, and support permitted renewal or relisting after the regular period. Prevent duplicates.

## Deferred experiments and decisions

- **Model comparison:** keep private desk photos and English notes as a regression case. Check German copy, sanded and oiled surface, cable openings, added back panel, minor scratches, and no invented cup or crack. 
- **Local inference:** the 2B Thinking model exhausted the remaining 1,837 tokens after a 6,355-token input. The Instruct variant returned a draft. Compare image resizing, context usage, latency and schema validity on the target server before further prompt tuning.
- **Draft style:** try a German prompt, 40–70 words and a 600-character validation limit together. Current limit is 350 characters. Defer style presets, streaming, per-node temperature and richer color/material mappings.
- **Automation:** consider automatic price acceptance only after measuring how often sellers correct proposals. Define opt-in rules, confidence thresholds and exceptions first. Keep publication permission separate.
