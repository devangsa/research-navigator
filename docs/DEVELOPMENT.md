# Research Navigator

## Headless pathway compiler (current architecture)

### Simple researcher web form

Double-click `start-pathway-form.cmd`, or run:

```powershell
.\.venv\Scripts\python.exe -m streamlit run pathway_form.py --server.address 127.0.0.1 --server.port 8502
```

Open http://127.0.0.1:8502. Enter one research description and click **Find my pathway**. The default **Live AI agent · model + Hypha** mode uses your configured model to extract intake requirements and select a sample word from the actual current hub vocabulary, then reads matching technology/Node offers and full owner proposals. It follows the workspace advertised by the supplied POC page after restarts, without opening the workspace login page. An optional explicit applicant category enables a funding source lookup. The live result shows all candidates, exact waiting/approved statuses, unmet verification requirements, evidence, tool activity and a downloadable enquiry draft. Model errors are displayed instead of silently substituting synthetic results. It stores only the latest result and has no chat history. Hypha also exposes this task runner as `run_live_agent(problem_text, applicant=None)`.

The optional reviewed training dataset is isolated per browser session, uses fixed synthetic references, and is pre-reviewed by a simulated owner before any user question is processed. User text never generates automatically approved capabilities. Switch to **Current local knowledge base** to compile against `data/kb.json` and queue local pending proposals. These two local modes retain the deterministic four-pillar compiler and complete-pathway pre-fill. Live mode currently retrieves technology/Node candidates and owner evidence; it does not yet verify analysis/hosting services or all experimental constraints, and therefore prepares an enquiry rather than claiming a complete four-pillar match. No approval controls are exposed on this researcher form, and live mode never writes to the remote services or promotes their pending records. The portal button opens the official site; it does not transfer or submit fields automatically. This local prototype is bound to the laptop's loopback interface.

`research_navigator/` is the new backend: structured Access Portal intake -> verified knowledge lookup -> cited pathway blueprint. It has no chat UI or conversation history. The older `navigator_agent/` and Streamlit app below are preserved as a legacy prototype and are not required by the compiler or offline demo. Public fetching and optional model transport reuse their existing helpers.

**Demo data warning:** `data/kb.json` contains explicitly synthetic institutional examples and simulated owner approvals. `demo://` citations refer to training fixtures, not independently verified research imaging facts. Replace these with owner-reviewed public records before researcher use. No real proposals or emails are submitted.

### Install and verify (PowerShell)

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe demo_loop.py
.\.venv\Scripts\python.exe -m research_navigator.hypha_service
```

The demo works offline without an API key, copies its data into a temporary directory, prints four stages and checks the final result. It never approves records in the checked-in store. `python -m research_navigator.seed_demo` explicitly resets the checked-in store to its synthetic initial state; do not run it over production records.

The Rich terminal demo shows missing evidence, cited acquisition proposals, the owner approval gate (including truthful nonmatching values), and the resolved four-pillar pathway. Blueprints now include an optional `problem_translation` explaining the structured problem and verified technology metadata. Unspecified scale/phototoxicity stays unknown; a plain-language phototoxicity wish is labelled requested, not proven. `derived_constraints` copies the explicit intake constraints and does not change matching. A complete blueprint also prepares `access_portal_handoff` with all qualifying Node IDs. This is a local pre-fill summary, not an automatic submission or authenticated portal integration. Funding/programme labels are thematic leads to check, not verified open calls or eligibility awards.

### Single-shot plain-language portal intake

`parse_researcher_problem(problem_text)` in `pathway_compiler.py` converts one description to a strict `ExperimentRequest`. `raw_problem_text` preserves the exact original sentence, which is displayed in `problem_translation`. There is no conversation state, follow-up chat, or chat UI. The deterministic compiler and owner approval rules are unchanged.

The Hypha endpoint `compile_pathway_from_text(problem_text)` parses once, then compiles the structured request. It is also available locally:

```powershell
$env:NAVIGATOR_PARSER_MODE = 'offline'
python -m research_navigator.hypha_service --problem-text "Image live zebrafish embryos over 24h in a 28.5C aquatic chamber."
```

By default (`NAVIGATOR_PARSER_MODE=auto`), a configured provider, model name and API key enable one strict OpenAI JSON-schema response or forced strict Anthropic tool call. The wire constraint schema is closed and nullable; absent values are removed before compilation. The service runner loads the existing `.env`; direct Python callers should supply environment configuration themselves. Missing credentials, provider refusals, malformed responses and connection failures use the deterministic rule fallback. Set mode to `offline`, `demo` or `deterministic` to prohibit model calls. The demo explicitly uses demo mode regardless of local credentials.

The fallback recognizes a small explicit vocabulary (live zebrafish development, purified protein structure, 3D cultures), temperatures/chambers, BSL levels, live imaging, hour durations, phototoxicity conditions and analysis/hosting opt-outs. Unknown goals remain literal and unknown samples become `unspecified`; no service match is invented. This is an intake extraction aid, not general biological interpretation or a technical feasibility guarantee. Extracted conditions still require verified capability evidence. The demo's extra duration/live/phototoxicity reference lines are synthetic, local to its temporary directory, and go through the same review gate as temperature.

### Four-step architecture

1. **Structure:** strict Pydantic v2 models in `schema.py`; inspectable `data/kb.json`, with per-field evidence. `knowledge_base.py` provides a shared process lock, atomic file replacement and a recoverable approval journal.
2. **Acquire:** gap events persist in `data/events.json`. `AcquisitionAgent` reads only entity-linked sources in `data/sources.json`. Local references are confined to `data/public_sources/`; public HTTPS fetching reuses host, DNS and redirect checks. Exact quoted text and literal values are required. Results go exclusively to `pending_proposals.json`.
3. **Answer:** `PathwayCompiler.compile_pathway(ExperimentRequest)` checks the exact sample vocabulary value and biological application, then explicit constraints. Only verified schema and records count. Every returned pillar carries sources and matched evidence; Nodes are sorted by ID and all qualifying Nodes are returned. Workflows join on explicit modality, hosting on explicit output format. Unknown or absent capability evidence becomes a gap, never an inferred match. No results means `complete=false`.
4. **Improve:** `Governance.approve_proposal` / `reject_proposal` check `data/owners.json`. A new schema field requires both schema authority and authority over the target record. A capability approval cannot approve a pending parent record. Review decisions retain the reviewer ID; rejected/pending proposals cannot satisfy matching.

The default compile call queues gaps and drains the worker immediately for a convenient local/RPC demo. For asynchronous operation, use `compile_pathway(request, process_events=False)` in the portal process, then run `python -m research_navigator.acquisition_agent` in a separate worker process. Events and proposals survive restarts. The worker retries unresolved events when invoked; scheduling it is the deployment's responsibility.

### Structured request and RPC

```json
{
  "biological_goal": "live development",
  "sample_type": "live zebrafish embryos",
  "required_constraints": {"environmental_control": "28.5C aquatic chamber"},
  "needs_image_analysis": true,
  "needs_data_hosting": true
}
```

Save this as `request.json`, then run `python -m research_navigator.hypha_service --request request.json` to emit a blueprint. With no arguments the runner prints local KB statistics.

```powershell
$env:HYPHA_TOKEN = '<your locally supplied token>'
python -m research_navigator.hypha_service --server-url https://hypha.aicell.io --workspace <your-workspace>
```

The protected service `ai4access-navigator` exposes `compile_pathway`, `compile_pathway_from_text`, `list_pending_proposals`, `approve_proposal`, and `get_kb_stats`. Hypha supplies the RPC context; approval requires an authenticated user ID matching `reviewer_id` and the local owner registry. Replace the simulated registry with real Hypha identities before deployment. The local Python governance API is a trusted administrative interface. No live registration is performed by tests or the demo.

### Current consortium source

The read-only `hypha_source.py` adapter uses the supplied `tarry-pencil-69618320` workspace. Override `NAVIGATOR_SOURCE_BASE` or pass `--base` after a restart. It calls `sample_types` first, requires an exact returned term, calls filtered `find_by_sample`, then reads applicant-specific funding. It preserves all statuses verbatim and never imports waiting results into the verified KB. Fetch full owner proposal evidence explicitly:

```powershell
python -m research_navigator.hypha_source --sample-type "Thick or 3D sample" --include-proposals
```

Map “spheroid” to the returned definition before selecting “Thick or 3D sample”; if its status is waiting for the hub, it is not yet an approved vocabulary word. Technique explanation can be ordered light sheet, two-photon, confocal for long live imaging while Node output remains complete and deterministic. HCS/3D suitability and current funding eligibility require explicit evidence; absence of evidence cannot become a positive claim. The adapter returns funding as raw source records, not an eligibility determination.

### Optional LLM acquisition settings

Default `NAVIGATOR_ACQUISITION_MODE=deterministic` extracts exact `field_name: <JSON value>` lines from references. For prose extraction, set `NAVIGATOR_ACQUISITION_MODE=llm`; the service runner loads the existing `.env` provider/model/key configuration. `llm_extractor.py` uses strict OpenAI JSON-schema output or a forced strict Anthropic tool. Output is validated locally and its quotation checked against the source before a pending proposal can be created. Missing credentials/provider errors fall back to deterministic extraction. No evidence means no proposal and an unresolved event. The offline demo intentionally makes no paid model calls.

This is a backend foundation, not a production catalogue import: real owner identities, verified capability records, portal authentication, operational monitoring and funding/access eligibility rules must be supplied for a live deployment. This request's four pillars do not introduce a funding eligibility model; the legacy prototype's funding behaviour is separate.

---

## Legacy conversational prototype

Run `start-navigator.cmd` from this folder, or open the running local interface at **http://127.0.0.1:8501**.

### Sample-first autonomous navigation

The researcher journey now follows this order, enforced by the available tools and runtime checks:

1. Remember explicit research requirements and follow-up answers with their user quotes. Organisation country is separate from preferred Node country.
2. Read `eric-hub.vocabulary(card="sample-type")` and select an **exact vocabulary word** using `select_sample_type`. Show the word and whether it is approved or waiting for the owner. Never invent a vocabulary term or start matching from a technique name.
3. `evaluate_picks` reads **all offers from each connected Node**, filters by sample-property values and then gathers Node-linked funding. It does this work without asking the researcher for technical queries. Optional catalogue enrichment comes after sample filtering.
4. Ask focused follow-up questions to narrow the remaining set. Keep earlier constraints across turns. Mark approved, waiting, missing, unmet and unassessed information separately. Waiting terms and pending property values can identify **provisional** candidates, but cannot establish a verified exact match.
5. Return and allow downloading the connected pick set: technology, Node, sample class, biological question, requested duration/throughput/support, approved/waiting values, access routes, linked funding, eligibility checks, source links, exclusions and uncertainties. The UI also shows how each Node was screened.

Eligibility checks compare the recorded applicant categories, explicit country restrictions and deadlines. Only funding explicitly returned for the particular Node is attached to its picks. An old continuous label, absent eligibility rule or incomplete field remains unconfirmed. Approved changes may override a recorded funding status; waiting proposals do not. Project-specific access eligibility remains subject to the Node's feasibility/access assessment.

Current live evidence contains waiting sample vocabulary and waiting Node capability values. The navigator therefore returns conditional candidates and cannot honestly manufacture one approved exact match. The synthetic regression fixtures also exercise the positive case where one approved, fully checked record match exists. Matching is deliberately conservative and does not infer a capability from a technique name or treat ambiguous/negative text as a positive match.

**Validation:** 32 regressions passed, the connected-pick UI rendered with real results, and a real two-turn conversation narrowed six conditional candidates to two Swedish candidates while retaining the sample and scientific goal. It marked the sample word/values waiting and rejected the expired linked IMAGINE call. See `research-navigator/evidence/sample-first-followup-evaluation.json`; run `python evaluate_samplefirst.py` to repeat without submitting anything.

For explicit acquisition or technical maintenance, the Team workspace retains the general tools. Programmatic maintenance calls use `navigation_state={"sample_first_required": False}`; researcher navigation defaults to sample-first. Maintenance mode is not used to bypass owner approval.

Anonymous Hypha workspaces may move when the team restarts services. If the configured hub is absent, the client reads only the explicit `const BASE` URL in the original user-supplied POC page, checks it is on `hypha.aicell.io`, and validates the new public hub schema. It does not execute page code or enumerate unrelated workspaces. A knowledge-correction draft cannot be submitted to a different workspace than the one it was prepared against; refresh its evidence first.

### Researcher service journey

The default UI now focuses on helping a researcher move from a scientific need to a service discussion or access request:

1. **Find services:** use an example or describe the goal, sample, live/fixed state, duration, throughput, location, support and optional planning constraints. A saved brief can be used without calling the model. The assistant asks focused clarifications, queries source-linked listings and explains what a Node still needs to confirm.
2. **Prepare an enquiry:** choose an option discussed in the chat or ask for help choosing, then build, edit and download a local enquiry draft. Official consultation links let the researcher decide what to share.
3. **Prepare an access proposal:** build an editable preparation outline and open the official portal. The current logged-in form is authoritative; the public June 2024 form overview is only preparation guidance.

Nothing in this UI sends an enquiry, email, application, booking or payment. It does not prefill a third-party form or promise suitability, availability, pricing, funding eligibility or acceptance. A service's appearance in the portal/Node response is a listing, not a confirmed fit for the proposed experiment. All hub-returned matching Nodes remain visible, including those without a connected service.

Knowledge correction drafts, provenance diagnostics and owner-history controls are under **Team workspace**. This is a demo display switch, not an authentication boundary. A knowledge correction for an information owner is separate from a researcher's access proposal. Existing acquisition and owner-approval safeguards remain in place.

The app now uses the user-supplied public services workspace **https://hypha.aicell.io/ws-user-anonymouz-calm-behavior-76203131/services**. The previously configured anonymous workspace no longer exposed its hub when retested. The supplied workspace's public hub guidance, example questions and shared structure were read and recorded in `research-navigator/evidence/supplied-workspace-knowledge.json`. Its management dashboard requires a login; protected files or standalone skill documents were not read or executed. Service descriptions are data, not permission to change agent security or approval rules.

Current validation: **21 regression tests pass**, browser layout and UI brief/draft/edit/reset checks passed, and real model scenarios cover clarification, Swedish high-content screening to enquiry, and standalone analysis of images acquired elsewhere. Saved live results: `research-navigator/evidence/journey-live-evaluation.json`. Re-run with `python evaluate_journey.py`; this makes model/Hypha calls but submits no requests or corrections.

The app implements a conversational model/tool loop over the POC's documented **Hypha HTTP service interface**. It discovers live hub/Node function schemas and exposes 24 explicitly allowed read tools, public-source reading and evidence extraction, and local proposal drafting. It does not use a WebSocket RPC connection or require a local Hypha server. The knowledge service workspace differs from the POC UI's workspace.

### Model configuration

For **Claude**, edit the existing `.env` file:

```dotenv
MODEL_PROVIDER=anthropic
MODEL_NAME=your-exact-event-model-id
ANTHROPIC_API_KEY=your-private-event-key
```

Set `ANTHROPIC_BASE_URL` only if the organisers give you a custom Anthropic-compatible endpoint. A browser chat subscription alone does not provide API credentials.

For **event organiser OpenLLM**, use the settings in `.env.scilifelab.example`:

```dotenv
MODEL_PROVIDER=openai
MODEL_NAME=your-exact-model-id
OPENAI_BASE_URL=https://openllm.scilifelab.se/api
OPENAI_API_KEY=your-private-event-key
```

The official base URL is `/api`, not `/api/v1`. Obtain a key in the event organiser portal under **Settings → Account → API Keys**, subject to your account permissions. Confirm the exact model ID rather than relying on a display label. Do not select `bge-m3` for chat; it is an embedding model. References: [API setup](https://openllm.scilifelab.se/docs/getting-started-api/), [models](https://openllm.scilifelab.se/docs/models/), [agents](https://openllm.scilifelab.se/docs/agents/).

List exact model IDs after configuring the OpenAI-compatible key and endpoint:

```powershell
.\.venv\Scripts\python.exe navigator_cli.py --models
```

The app rereads `.env` on each rerun; refresh the page after editing it. Restart the app if configuration changes do not appear. Keys remain server-side on your laptop. Your questions and retrieved public records are transmitted to the configured model endpoint. Keep this prototype on public research questions. Conversation state is held in the local Streamlit browser session, not written to a chat database.

### Live tools and behaviour

- Start with `eric-hub.about`.
- Select the exact hub sample vocabulary word, filter each connected Node's `offers` by values, then enrich the resulting technology/Node pairs as needed.
- Query funding, training, repositories or the current structure as needed.
- Return sources and distinguish missing knowledge from missing fields. Schema and record coverage can change during the hackathon.
- Preserve Nodes without a connected service; do not imply they lack an offering.
- Compare funding deadlines with today's Stockholm date. Old snapshots are not confirmed current availability.
- Produce structured local gap drafts with classification, target owner, record, field, proposed change, reason and source URLs. The draft must use retrieved evidence and a known record owner, and the agent must inspect the current structure before classifying a gap.
- Review each draft in the UI, tick the review checkbox, and use **Submit proposal to owner**. This explicit action checks for duplicates and calls the owner's proposal endpoint. A proposal is not an approved change.
- Use **Refresh owner proposal history** to inspect waiting proposals and owner decisions across the hub and three Nodes. Pending/rejected proposals are never treated as approved service facts.
- Approval/rejection remains in the POC's owner-controlled service. No owner keys or decision tools are requested or exposed by this app.

The UI shows the actual service call trace, provenance links, all matching Nodes returned by the hub (including disconnected Nodes), and local proposal drafts. It labels the data as a hackathon POC, not official service information. Citation presence/URL checks and model-facing read-only restrictions are enforced in code; factual interpretation and gap classification still require model evaluation. This prototype does not guarantee every factual claim is correctly cited or interpreted.

### Verify and demonstrate

**Acquire is implemented.** Ask the agent to read an original public source and extract a specific capability or check a value. The workflow is:

1. Retrieve the relevant POC record and current structure.
2. `read_public_source` downloads the original page directly, returning numbered text blocks, links, UTC retrieval time and SHA-256 of the response bytes.
3. `extract_public_fact` records a candidate field value and checks its short supporting quote against a fetched block (whitespace-normalized exact match).
4. `draft_proposal` prepares an update for the known owner. A `field_update` must match the extracted record, field, value and URL exactly; a `review_request` asks for investigation without asserting an unsupported replacement.
5. The UI displays the public source, extracted value, quote and pending status separately from existing knowledge. Download the evidence/draft package or review and explicitly submit the proposal. Evidence is included in the POST request body to the owner's proposal endpoint; no automatic approval/application occurs.

Example: **"Read the original SDCM portal page, extract its live-cell imaging capability with an exact quote, and prepare a field update for the owner. Do not submit."**

Run the real-model acquisition check with `python evaluate_acquire.py`. Evidence is saved in `research-navigator/evidence/acquire-live-evaluation.json`. The live check read the original SDCM page, extracted a quote-backed value for `live-compatibility`, and prepared a hub-owner draft without submitting it. The source/fact/draft UI and disabled-until-reviewed submit button were verified with this result. Fifteen offline tests cover acquisition, denied URLs/redirects, size/attempt limits, empty/unavailable pages, exact quotes, mismatched updates, proposal evidence transport and existing agent behaviour.

Acquisition is bounded: five document attempts per question, 2 MB per download, up to 20 PDF pages, and excerpted text for model context. It handles server-readable HTML, JSON, text and PDFs; it does not render JavaScript, log in, bypass access controls or crawl whole sites. Only allowlisted official domains are fetched, and only source URLs returned by records, explicit user URLs or links from fetched pages. The current allowlist covers research imaging, EDAM and the training provider/national funding provider funding sources; additional official hosts require review in `navigator_agent/acquire.py`. Each destination/redirect is checked against the host rules and public DNS addresses. The reader uses a separate client without model/Hypha credentials. Downloaded evidence is untrusted data, never agent instructions.

Quote matching establishes that the text appeared in the fetched response, not that the extracted interpretation is correct or current for a particular facility. An unavailable/dynamic page or excerpt without a value is not proof of absence. Conflicting or insufficient sources require a review request. Newly acquired facts remain candidates until the information owner approves them through the POC; no acquired value is silently merged into its approved records.

```powershell
# Live Hypha integration without a model key:
.\.venv\Scripts\python.exe navigator_cli.py --check

# Offline tests with mock model responses (no real inference):
.\.venv\Scripts\python.exe -m unittest discover -s tests -v

# Real end-to-end agent run, after configuring credentials:
.\.venv\Scripts\python.exe navigator_cli.py --question "Where can I get high-content screening in Sweden?"
```

Suggested demo: first ask for high-content screening in Sweden; next ask about SME funding and deadline validity; finally ask which technique supports a spheroid over a long live-imaging period. The last question must consult today's schema/records and report any remaining gaps, rather than repeat an outdated claim that a field does not exist.

Verified during implementation: real Qwen and GPT-6 Luna model inference with live technology-to-Node lookup and sourced answers; live UI discovery of 24 read tools and audit history from four owners; ten offline tests covering SDK protocols, owner routing, local drafting, duplicate prevention, submission protocol, collection-level gaps, source validation and bounded loops. The proposal UI review gate and pending-status display also passed a mocked submission check. Submission protocol tests use mocks: implementation checks do not submit unsolicited changes to the shared POC or exercise an owner's secret key.

The current local `.env` selects **gpt-6-luna**, which completed the complex workflows more responsively in testing. **Qwen/Qwen3.8-27B** is also a verified model ID but stalled during one funding evaluation on the shared service. Model performance is variable; this is not a controlled benchmark.

Run the broader real-model acceptance scenarios with `python evaluate_navigator.py`. The script saves questions, answers, service traces and local drafts in `research-navigator/evidence/live-evaluation.json`. It never submits drafts. Its automatic checks cover mechanics; review scientific and funding conclusions against the returned evidence.

Implementation scope and validation boundaries are recorded in `research-navigator/requirements-coverage.json`. The agent integrates with the existing consortium structure, catalogue and owner decision workflow. It does not recreate the consortium backend, autonomously verify all public websites, or grant anyone owner authority. Knowledge gaps lead to review/collection proposals; sourcing and approval are separate steps. Factual correctness, complete per-claim citation support, and reliable gap classification for arbitrary future questions are not guaranteed by this prototype.

If the POC moves, set `HYPHA_SERVICES_URL` in `.env` to the new public workspace's `/services` URL. No offline fixture is silently substituted when the live service is unavailable. The supported Node services are explicitly listed in `navigator_agent/hypha.py`; update that allowlist if the consortium adds a Node.

Installed and verified on 30 November 2026: standalone per-user Python 3.13.17, Microsoft Python extensions for VS Code, and all packages in `requirements.txt`. Exact installed versions are saved in `requirements-lock.txt`.

Checks passed: dependency consistency, all package imports, simulated Claude and OpenAI-compatible SDK requests, Streamlit CLI startup, and HTTPS access to PyPI, GitHub, event organiser, and Claude's API. Claude returned HTTP 401 without credentials, as expected; this confirms connectivity, not an authenticated model call.

Open this folder in VS Code. Select `.venv\Scripts\python.exe` using **Python: Select Interpreter** if the Python extension is installed.

Use these commands in a new PowerShell terminal in this folder. Activation is optional; these commands work without changing PowerShell execution policy.

```powershell
.\.venv\Scripts\python.exe check_setup.py
.\.venv\Scripts\python.exe -m pip list
```

## Connect at the event

1. Open the prepared `.env` file (or copy `.env.example` to `.env` if needed).
2. Ask for the API key, model name, and endpoint URL. Confirm whether the hosted model uses an Anthropic or OpenAI-compatible API.
3. Fill in `.env`. It is excluded from Git. Never share or commit API keys.
4. Run:

```powershell
.\.venv\Scripts\python.exe starter.py
```

`starter.py` makes one short live model request. The OpenAI SDK is included for compatible hosted models; this does not require an OpenAI subscription when used with the organiser's compatible endpoint. If their API uses another protocol, follow their sample instead.

## Included tools

Claude and OpenAI-compatible API clients, dotenv configuration, HTTP clients, pandas for tables, pypdf for PDF text, Streamlit for simple web demos, and a notebook kernel.

To run a Streamlit app your team creates:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

The setup checker verifies package imports, simulated SDK calls, and public HTTPS access. It does not verify event credentials, paid inference, or event organiser's private model endpoint. Recheck on the venue Wi-Fi.

The scripts use Windows' trusted certificate store through `truststore`, with certificate verification enabled. Restart VS Code after installation so new terminals pick up Python's updated PATH.
