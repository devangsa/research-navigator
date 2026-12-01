# Research Navigator

An AI-assisted single entry point for discovering research imaging services, with a deterministic pathway compiler and owner-governed knowledge curation.

Built for the [event organiser AI Hackathon, 1 December 2026](https://www.scilifelab.se/event/hackathon-ai-agents-transforming-life-sciences-medicine-and-healthcare/), using the [official repository template](https://github.com/ScilifelabDataCentre/scilifelab-hackathon-20261201).

## Team

**Team name:** Research Navigator

| Name | Affiliation | GitHub |
|------|-------------|--------|
| devangsa | Independent hackathon participant | [@devangsa](https://github.com/devangsa) |

Additional consortium/team contributors can be added by their owners. This is a participant prototype, not an official research imaging service or endorsement by the listed organisations.

## Project description

Researchers often know their biological question but not the imaging technology, facility or analysis service they need. The Research Navigator uses an AI model to interpret a single problem description, map the sample to the hub vocabulary and retrieve connected technology/Node candidates through Hypha. A separate deterministic compiler builds four-pillar pathways exclusively from verified structured knowledge; missing information triggers evidence-backed proposals that require owner approval. The result is a problem-driven route toward technical feasibility assessment and access, with sources and explicit approval status rather than guessed capabilities.

## Results / demo

**Validated locally:** 65 tests plus 10 subtests; a real configured-model + live-Hypha zebrafish task; and the offline four-stage governance demo.

> I need to track blood vessel formation in live zebrafish embryos over 24 hours in a 28.5C aquatic chamber without phototoxicity, and host the 3D datasets.

The live agent maps this to **Embryo or small transparent organism**, reads the returned technologies and every connected Node, retrieves owner proposal evidence, and prepares an enquiry draft. In the tested live snapshot it returned five technology/Node candidates. The vocabulary and capability values were waiting for owner approval: the agent therefore **did not claim a complete verified match**.

The offline demo uses **explicitly synthetic records and simulated owners**. It shows missing evidence -> 12 cited proposals -> owner approval -> an identical request returning Lattice Light Sheet Microscopy, both qualifying training Nodes, Fiji BigStitcher and OME-Zarr hosting. The nonmatching training Node's 20C chamber is stored accurately and excluded from a 28.5C request. Synthetic capabilities, including phototoxicity conditions, are not real facility claims.

```mermaid
flowchart LR
  Q[Single researcher intake] --> AI[AI requirement extraction]
  AI --> V[Hub sample vocabulary]
  V --> H[Live Hypha source tools]
  H --> C[Sourced candidates and enquiry draft]
  Q --> K[Deterministic verified-KB compiler]
  K --> P[Four-pillar pathway and local portal pre-fill]
  K --> G[Missing evidence events]
  G --> A[Background acquisition]
  A --> R[Pending proposals]
  R --> O[Owner review]
  O --> K
```

This is **single-shot task execution, not a chatbot**: no conversational history or chat interface. The live adapter currently does not verify all experimental constraints, analysis workflows or hosting services, so it returns candidates/enquiry drafts. Complete four-pillar pre-fill is demonstrated against the local verified training KB. No proposals, emails or portal forms are automatically submitted.

## Presentation

See [presentation/README.md](presentation/README.md) for the pitch and demonstration walkthrough. A slide PDF/video has not yet been added.

## How to run the code in this repository

Python **3.13+**. The project follows the template's uv workflow; pip also works.

```bash
uv sync
cp .env.example .env
# Edit .env locally with the organiser's key and exact model ID.
uv run check_keys.py
uv run streamlit run pathway_form.py --server.address 127.0.0.1 --server.port 8502
```

Open **http://127.0.0.1:8502** and click **Find my pathway**. The default **Live AI agent · model + Hypha** mode uses your configured model and current public Hypha services. Optional applicant type filters the funding lookup; funding source records do not establish current eligibility.

For a complete offline example, select **Reviewed training example (synthetic)** in the form. It uses isolated, fixed pre-reviewed training data; it never auto-approves capabilities inferred from user input.

On Windows, after creating `.venv`, double-click `start-pathway-form.cmd`. Alternatively:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run pathway_form.py --server.address 127.0.0.1 --server.port 8502
```

Offline demo and tests require no key and make no paid inference calls:

```bash
uv run python demo_loop.py
uv run python -m pytest -q
```

### API key

The [event organiser Open LLM portal](https://openllm.scilifelab.se/) provides organiser-managed model access. Store your private key in `.env`, which is ignored by Git.

| Variable | Purpose |
|----------|---------|
| `MODEL_PROVIDER` | `openai` for the organiser's compatible endpoint, or `anthropic` |
| `MODEL_NAME` | Exact model identifier available to your account |
| `OPENAI_API_KEY` | Organiser-provided key for OpenAI-compatible access |
| `OPENAI_BASE_URL` | Endpoint, normally `https://openllm.scilifelab.se/api` for this event |
| `ANTHROPIC_API_KEY` | Required only when using the Anthropic provider |
| `ANTHROPIC_BASE_URL` | Optional custom Anthropic endpoint |

`check_keys.py` lists accessible models and optionally tests the configured model. It also accepts the template's `OPENLLM_API_KEY`, `OPENLLM_BASE_URL` and `OPENLLM_MODEL` aliases for that check. The Navigator itself uses the provider variables above.

### Headless service and curation

```bash
uv run python -m research_navigator.hypha_service
uv run python -m research_navigator.hypha_service --problem-text "Image live zebrafish embryos at 28.5C"
uv run python -m research_navigator.acquisition_agent
# Optional authenticated registration:
uv run python -m research_navigator.hypha_service --server-url https://hypha.aicell.io --workspace YOUR_WORKSPACE
```

Set `HYPHA_TOKEN` locally for authenticated registration. RPCs include `compile_pathway`, `compile_pathway_from_text`, `run_live_agent`, `list_pending_proposals`, `approve_proposal`, and `get_kb_stats`. Replace simulated owner IDs in `data/owners.json` before any real deployment. New schema fields require schema authority plus authority over the target record. A capability approval cannot approve a pending parent record.

`NAVIGATOR_PARSER_MODE=offline` disables model use in the local text parser. `NAVIGATOR_ACQUISITION_MODE=llm` enables optional strict structured source extraction; deterministic extraction is the default. Live AI mode explicitly reports model failures and never substitutes synthetic results. It follows the current workspace advertised by the supplied POC page, since anonymous workspace addresses change on restart.

### Repository structure

| Path | Role |
|------|------|
| `research_navigator/` | Strict schema, verified-KB compiler, live agent, acquisition and governance |
| `pathway_form.py` | Single-question web form, evidence and downloadable handoff |
| `demo_loop.py` | Offline Morning Fail -> Tonight Answer demonstration |
| `data/` | Clearly labelled synthetic KB, references and simulated owner registry |
| `tests/` | Offline regression, governance, parser and web-form tests |
| `navigator_agent/` | Preserved prototype helpers, provider transport and public-source safety logic |
| `navigator_app.py` | Legacy conversational prototype; not the current single-shot interface |
| `research-navigator/evidence/` | Minimal public source snapshots required by regression tests |
| `docs/DEVELOPMENT.md` | Detailed development and legacy notes |

Real deployment requires verified service records, authenticated owners, portal integration and current access/funding checks. This public repository contains no API keys, `.env`, virtual environment, local session logs or evaluation transcripts. Template licensing is retained in [LICENSE](LICENSE).
