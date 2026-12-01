"""Researcher service-discovery and local enquiry/access preparation interface."""
import json
import os
import traceback
from pathlib import Path

from dotenv import load_dotenv
import streamlit as st

from navigator_agent.agent import ConfigurationError, Model, answer, configuration
from navigator_agent.hypha import DEFAULT_BASE, HyphaError, HyphaKnowledge
from navigator_agent.journey import ACCESS_URL, HELP_URL, PORTAL_URL, PROCESS_URL, PROPOSAL_URL, BRIEF_FIELDS, brief_text, handoff_draft, service_options

load_dotenv(Path(__file__).with_name(".env"), override=True)
st.set_page_config(page_title="Find imaging services | Research Navigator", page_icon="🔬", layout="wide")
for key, default in {"messages": [], "profile": {}, "navigation_state": {"sample_first_required": True}}.items():
    if key not in st.session_state:
        st.session_state[key] = default

with st.sidebar:
    st.markdown("### Research Navigator")
    st.caption("Research Navigator")
    st.caption("Research imaging service discovery")
    st.link_button("Browse all services", PORTAL_URL, use_container_width=True)
    st.link_button("Get expert advice", HELP_URL, use_container_width=True)
    st.divider()
    if st.button("Start a new project", use_container_width=True):
        for key in list(st.session_state):
            if key.startswith(("brief_", "enquiry_", "proposal_")) or key in {"messages", "profile", "audit", "navigation_state"}:
                del st.session_state[key]
        st.rerun()
    team_view = st.toggle("Team workspace", value=False)
    if team_view:
        st.caption("Demo display switch, not access control. Information owners retain approval authority.")
    try:
        provider, model_name = configuration()
        ready = True
    except ConfigurationError as exc:
        ready, configuration_message = False, str(exc)
    st.caption("Assistant ready" if ready else "Assistant needs configuration")
    st.caption("Use a non-confidential research summary. Messages and retrieved public evidence go to the configured model service. Drafts remain in this session until downloaded or copied.")
    if team_view:
        with st.expander("Connection and owner history"):
            st.code(os.getenv("HYPHA_SERVICES_URL") or DEFAULT_BASE, language=None, wrap_lines=True)
            st.caption(f"Model: {provider} / {model_name}" if ready else configuration_message)
            if st.button("Check knowledge connection"):
                kb = HyphaKnowledge()
                try:
                    tools = kb.discover()
                    st.success(f"Connected · {len(tools)} read-only tools")
                    st.code(kb.base_url, language=None, wrap_lines=True)
                    if kb.connection_notice:
                        st.caption(kb.connection_notice)
                    st.json(kb.call("eric_hub__about", {}))
                except HyphaError as exc:
                    st.error(str(exc))
                finally:
                    kb.close()
            if st.button("Refresh owner proposal history"):
                kb = HyphaKnowledge()
                try:
                    kb.discover()
                    st.session_state.audit = {owner: kb.call(owner.replace("-", "_") + "__proposals", {}) for owner in ("eric-hub", "node-sweden", "node-france", "node-czech-republic")}
                except HyphaError as exc:
                    st.error(str(exc))
                finally:
                    kb.close()
            if st.session_state.get("audit"):
                st.json(st.session_state.audit)

st.caption("RESEARCH NAVIGATOR")
st.title("From your scientific question to the right imaging pathway")
st.write("A single entry point to imaging technologies, expertise, analysis workflows and data services. Start with your sample and research question; we will narrow the connected options with you.")
st.caption("Hackathon prototype using public records. Sources may be snapshots; the facility confirms feasibility, availability and costs.")
discover_tab, enquiry_tab, access_tab = st.tabs(["1 · Find services", "2 · Prepare an enquiry", "3 · Prepare an access proposal"])


def selected_options():
    for message in reversed(st.session_state.messages):
        if message.get("navigation"):
            return message["navigation"]["picks"]
    options = {}
    for message in st.session_state.messages:
        for option in message.get("service_options", service_options(message.get("trace", []))):
            options[option["id"]] = option
    return list(options.values())


def show_service_options(options):
    if not options:
        return
    st.markdown("**Services and facilities to discuss**")
    st.caption("These are listings from the returned records. The facility will assess the fit for your experiment; the list is not a suitability ranking.")
    st.dataframe([{"Service": o["technology"], "Node": o["node"], "Country": o["country"], "Evidence": o["listing_status"], "Node details": o["source_url"]} for o in options], hide_index=True, column_config={"Node details": st.column_config.LinkColumn("Node details")}, use_container_width=True)


def show_navigation(navigation, index):
    choice = navigation.get("sample_choice")
    if choice:
        label = "Approved vocabulary word" if choice["status"] == "approved" else "Vocabulary word waiting for owner approval"
        st.info(f"Sample-type word used: {choice['term']} · {label}")
        st.caption(choice.get("mapping_note", ""))
    picks = navigation.get("picks", [])
    if picks:
        st.markdown("**Your connected service picks**")
        st.caption("Conditional picks remain provisional. Waiting values cannot establish a confirmed match.")
        st.dataframe([{"Technology": p["technology"], "Node": p["node"], "Country": p["country"], "Sample value": ", ".join(sorted({row["status"] for row in p.get("sample_filter", {}).get("values", [])})), "Match status": p["status"], "Funding": p["funding_summary"]} for p in picks], hide_index=True, use_container_width=True)
        for pick_index, pick in enumerate(picks):
            with st.expander(pick["technology"] + " · " + pick["node"]):
                st.markdown("**Research constraints and evidence**")
                st.dataframe([{"Criterion": c["label"], "Your requirement": c["requested"], "Approved values": "; ".join(map(str,c["recorded_values"])) or "Not recorded", "Check": c["status"], "Reason": c["reason"]} for c in pick["checks"]], hide_index=True)
                if pick.get("property_values"):
                    st.markdown("**Values returned by this Node**")
                    st.dataframe(pick["property_values"], hide_index=True)
                st.write("Access eligibility: " + pick["access_eligibility"]["status"])
                st.caption(pick["access_eligibility"]["reason"])
                st.markdown("**Funding connected to this Node**")
                if not pick["funding"]:
                    st.write(pick["funding_summary"])
                for fund in pick["funding"]:
                    st.write(fund["label"] + " · " + fund["eligibility"])
                    st.caption(str(fund.get("covers") or "Coverage not recorded"))
                    st.dataframe(fund["checks"], hide_index=True)
                    if (fund.get("source") or {}).get("url"):
                        st.markdown("[Funding source]("+fund["source"]["url"]+")")
                with st.expander("Connected knowledge-base records"):
                    st.json(pick["connected_records"])
    elif choice:
        st.info("No Node offer matched this sample word in the returned values. This does not establish that the infrastructure cannot support your project.")
    if navigation.get("screening"):
        with st.expander("How each Node was filtered"):
            st.dataframe(navigation["screening"], hide_index=True)
            st.caption(navigation["coverage"]["note"])
    if navigation.get("excluded"):
        with st.expander("Options outside your recorded constraints"):
            st.json(navigation["excluded"])
    if picks or navigation.get("excluded"):
        st.download_button("Download connected picks and eligibility checks", json.dumps(navigation,indent=2,ensure_ascii=False), file_name="ai4access-connected-picks.json", mime="application/json", key=f"picks_download_{index}")


def show_evidence(item, message_index):
    if item.get("sources"):
        with st.expander("Evidence and sources"):
            for url, name in item["sources"].items():
                st.link_button(str(name), url)
    if item.get("acquired_sources"):
        with st.expander("New public evidence awaiting review"):
            st.caption("Newly acquired values do not replace the information owner's approved records.")
            for page in item["acquired_sources"]:
                st.link_button(page["title"], page["url"])
                st.caption(f"Read {page['retrieved_at']}")
            for fact in item.get("extracted_facts", []):
                st.write(fact["field"] + ": " + fact["value"])
                st.text("Source passage: " + fact["quote"])
    if not team_view:
        return
    with st.expander("Team evidence and activity"):
        st.json({key: item.get(key, []) for key in ("trace", "extracted_facts", "acquired_sources")})
    for draft_index, draft in enumerate(item.get("drafts", [])):
        with st.expander(f"Knowledge correction · {draft['gap_type']} gap · {draft['owner']}"):
            st.caption("Internal knowledge correction, separate from a researcher's access proposal. Owner approval is required.")
            st.json(draft)
            key = f"knowledge_{message_index}_{draft_index}"
            if item.get("submissions", {}).get(str(draft_index)):
                st.json(item["submissions"][str(draft_index)])
            else:
                reviewed = st.checkbox("I reviewed this knowledge correction and its public evidence.", key=key+"_review")
                if st.button("Submit knowledge correction to owner", key=key, disabled=not reviewed):
                    kb = HyphaKnowledge()
                    try:
                        kb.discover()
                        response = kb.submit_proposal(draft)
                        item.setdefault("submissions", {})[str(draft_index)] = response
                        st.success("Request completed. The owner's returned status is shown below; this does not approve the change.")
                        st.json(response)
                    except HyphaError as exc:
                        st.error(str(exc))
                    finally:
                        kb.close()
    if item.get("acquired_sources") or item.get("drafts"):
        st.download_button("Download knowledge-review package", data=json.dumps(item,indent=2,ensure_ascii=False), file_name="navigator-owner-review.json", mime="application/json", key=f"evidence_download_{message_index}")


def choose_example(profile):
    st.session_state.profile = profile
    for key in BRIEF_FIELDS:
        default = [] if key == "support" else "Not sure" if key in {"sample_state", "funding_required"} else "Prefer not to say" if key == "affiliation" else ""
        st.session_state["brief_"+key] = profile.get(key, default)


pending_question = None
with discover_tab:
    if not st.session_state.messages:
        st.markdown("**Start with your research need**")
        examples = [
            ("Live 3D spheroids", {"goal": "Compare drug responses in live 3D spheroids over 48 hours", "sample": "3D spheroids", "sample_state": "Live", "duration": "48 hours", "scale": "Many compounds; exact count to discuss", "support": ["Experiment design", "Image acquisition", "Image analysis"]}),
            ("Analyse existing images", {"goal": "Find expert help to analyse microscopy images already acquired in our lab", "sample": "Existing microscopy images", "sample_state": "Existing image data", "support": ["Image analysis"]}),
            ("High-content screening", {"goal": "Find high-content screening services in Sweden", "location": "Sweden", "sample_state": "Not sure", "support": ["Image acquisition", "Funding guidance"]}),
        ]
        for column, (label, profile) in zip(st.columns(3), examples):
            column.button(label, on_click=choose_example, args=(profile,), use_container_width=True)
    with st.expander("Tell us about your project", expanded=not st.session_state.messages):
        st.caption("Complete what you know. Uncertain details can be discussed with an imaging expert. Please omit confidential or personal data.")
        profile = st.session_state.profile
        for field in BRIEF_FIELDS:
            default = [] if field == "support" else "Not sure" if field in {"sample_state", "funding_required"} else "Prefer not to say" if field == "affiliation" else ""
            st.session_state.setdefault("brief_"+field, profile.get(field, default))
        with st.form("research_brief_form"):
            goal = st.text_area("What scientific question do you want to answer?", placeholder="For example: compare drug responses in live 3D spheroids over 48 hours", max_chars=1800, key="brief_goal")
            left, right = st.columns(2)
            sample = left.text_input("Sample or existing image data", key="brief_sample", max_chars=250)
            states = ["Not sure", "Live", "Fixed", "Existing image data"]
            sample_state = right.selectbox("Sample state", states, key="brief_sample_state")
            duration = left.text_input("Duration / time resolution", placeholder="For example: 48 hours, every 10 minutes", key="brief_duration", max_chars=200)
            scale = right.text_input("Samples / conditions / compounds", key="brief_scale", max_chars=200)
            location = left.text_input("Location or access preferences", placeholder="Country, remote access, or no preference", key="brief_location", max_chars=200)
            types = ["Prefer not to say", "Academic / research organisation", "Industry / pharma", "Start-up / SME"]
            affiliation = right.selectbox("Organisation type (for relevant access and funding guidance)", types, key="brief_affiliation")
            applicant_country = left.text_input("Organisation country (for eligibility)", key="brief_applicant_country", max_chars=120)
            funding_required = right.selectbox("Does access need external funding?", ["Not sure", "Funding is essential", "Self-funded access is possible"], key="brief_funding_required")
            support = st.multiselect("Where would you like support?", ["Experiment design", "Image acquisition", "Image analysis", "Data management", "Training", "Funding guidance"], key="brief_support")
            with st.expander("Optional planning details"):
                title = st.text_input("Project title", key="brief_title", max_chars=180)
                timeframe = st.text_input("Preferred timing", key="brief_timeframe", max_chars=200)
                budget = st.text_input("Budget / funding needs", key="brief_budget", max_chars=200)
                desired_output = st.text_input("Desired measurement or output", key="brief_desired_output", max_chars=250)
            find = st.form_submit_button("Find suitable services", type="primary", disabled=not ready)
            save = st.form_submit_button("Save brief for enquiry")
        if find or save:
            st.session_state.profile = {"title": title, "goal": goal, "sample": sample, "sample_state": sample_state, "duration": duration, "scale": scale, "location": location, "affiliation": affiliation, "support": support, "timeframe": timeframe, "budget": budget, "applicant_country": applicant_country, "funding_required": funding_required, "desired_output": desired_output}
            if find:
                if not goal.strip():
                    st.warning("Add your scientific goal so the assistant can help identify a useful next step.")
                else:
                    pending_question = "Help me find suitable research imaging services for this research brief. Explain the evidence-backed options and what needs expert confirmation. Ask only the most useful missing questions and guide me to an enquiry or access proposal.\n\n" + brief_text(st.session_state.profile)
            else:
                st.success("Brief saved in this session. Open Prepare an enquiry or Prepare an access proposal to build your draft.")
    for index, item in enumerate(st.session_state.messages):
        with st.chat_message(item["role"]):
            st.markdown(item["content"])
            if item.get("navigation"):
                show_navigation(item["navigation"], index)
            else:
                show_service_options(item.get("service_options", service_options(item.get("trace", []))))
            show_evidence(item, index)
    question = st.chat_input("Describe your research need, or ask a follow-up…", disabled=not ready)
    pending_question = question or pending_question
    if not ready:
        st.info("The demo assistant needs configuration. You can still save a project brief, prepare an enquiry and use the official access links.")
    if pending_question:
        history = [{"role": m["role"], "content": m["content"]} for m in st.session_state.messages]
        st.session_state.messages.append({"role": "user", "content": pending_question})
        with st.chat_message("user"):
            st.markdown(pending_question)
        with st.chat_message("assistant"):
            kb, model = HyphaKnowledge(), None
            try:
                with st.status("Finding relevant services and next steps…", expanded=team_view) as status:
                    model = Model(provider, model_name)
                    def event(item):
                        if team_view:
                            st.write(("⚠ " if "error" in item else "✓ ") + item["tool"])
                    request_state = {**st.session_state.navigation_state, "sample_first_required": not team_view}
                    result = answer(pending_question, kb, model, history, on_event=event, navigation_state=request_state)
                    status.update(label="Your guidance is ready", state="complete", expanded=False)
                st.session_state.navigation_state = result["navigation_state"]
                st.session_state.messages.append({"role": "assistant", "content": result["text"], **{key: result[key] for key in ("sources", "trace", "drafts", "acquired_sources", "extracted_facts", "service_options", "navigation")}})
                st.rerun()
            except Exception as exc:
                # Persist frame locations only: no prompt, local values, keys or provider body.
                diagnostics = {"error_type": type(exc).__name__, "frames": [{"file": Path(frame.filename).name, "line": frame.lineno, "function": frame.name} for frame in traceback.extract_tb(exc.__traceback__)]}
                try:
                    error_file = Path(__file__).with_name(".setup") / "last-ui-error.json"
                    error_file.parent.mkdir(exist_ok=True)
                    error_file.write_text(json.dumps(diagnostics,indent=2),encoding="utf-8")
                except OSError:
                    pass
                code = getattr(exc, "status_code", None)
                if isinstance(exc, (ConfigurationError, HyphaError, ValueError)):
                    message = str(exc)
                else:
                    message = f"The assistant is unavailable ({'HTTP '+str(code) if code else type(exc).__name__}). You can prepare an enquiry or contact the team using the links above."
                st.error(message)
                st.session_state.messages.pop()
            finally:
                kb.close()
                if model:
                    model.close()


def handoff_panel(kind):
    is_proposal = kind == "proposal"
    st.subheader("Prepare your access proposal" if is_proposal else "Discuss your project with an imaging expert")
    st.write("Build an editable outline to help complete the official portal form." if is_proposal else "Create a project summary and questions for the team, even if you have not chosen a technique or facility.")
    options = {o["id"]: o for o in selected_options()}
    choice = st.selectbox("Service / Node to discuss", [""] + list(options), format_func=lambda value: "Help me choose a service and Node" if not value else options[value]["technology"] + " · " + options[value]["node"], key=kind+"_service_choice")
    notes = "\n\n".join(m["content"] for m in st.session_state.messages if m["role"] == "user")[:6000]
    seed = handoff_draft(st.session_state.profile, options.get(choice), notes, kind)
    draft_key = kind+"_draft_text"
    if draft_key not in st.session_state:
        st.session_state[draft_key] = seed
    if st.button("Build / refresh access outline" if is_proposal else "Build / refresh enquiry draft", key=kind+"_refresh"):
        st.session_state[draft_key] = seed
    st.caption("Select an option, then build or refresh your draft. Refresh replaces edits; otherwise they stay in this session.")
    draft = st.text_area("Your editable access outline" if is_proposal else "Your editable enquiry", height=390, key=draft_key)
    st.download_button("Download access outline" if is_proposal else "Download enquiry draft", data=draft, file_name="eurobioimaging-access-outline.txt" if is_proposal else "eurobioimaging-enquiry.txt", mime="text/plain", key=kind+"_download")
    st.caption("Prepared locally. Nothing has been sent, submitted or booked.")
    left, right = st.columns(2)
    if is_proposal:
        left.link_button("Open official access portal", PROPOSAL_URL, type="primary", use_container_width=True)
        right.link_button("Read access instructions", ACCESS_URL, use_container_width=True)
        st.markdown("The [portal instructions]("+ACCESS_URL+") explain login and how to proceed when your technology or location is undecided. Check the current form after login; this outline is preparation. The [access process]("+PROCESS_URL+") includes the Node's technical feasibility assessment.")
    else:
        left.link_button("Get expert advice", HELP_URL, type="primary", use_container_width=True)
        right.link_button("Browse services and Nodes", PORTAL_URL, use_container_width=True)
        st.markdown("Use the [official consultation page]("+HELP_URL+") or a Node's contact information to discuss your project. Copy the parts of your draft you want to share. For a known Node, the [access guidance]("+ACCESS_URL+") recommends contacting its staff before applying.")


with enquiry_tab:
    handoff_panel("enquiry")
with access_tab:
    handoff_panel("proposal")
