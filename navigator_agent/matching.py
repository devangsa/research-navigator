"""Conservative, evidence-linked research matching and funding eligibility checks."""
from __future__ import annotations

from datetime import datetime
import re
from zoneinfo import ZoneInfo

from .hypha import HyphaError
from .journey import service_options

REQUIREMENT_FIELDS = ["biological_question", "sample_type", "sample_state", "imaging_duration", "throughput", "desired_output", "support", "location", "applicant_type", "applicant_country", "career_stage", "funding_required", "access_mode", "timeframe", "budget"]
REQUIREMENTS_TOOL = {"name": "set_research_requirements", "description": "Remember or revise research constraints explicitly stated by the user. Each value must be copied from an exact user quote, not inferred from a technology name or desired Node country. Applicant country is the organisation's country, not the visit destination. State persists across turns.", "parameters": {"type": "object", "additionalProperties": False, "properties": {"updates": {"type": "array", "maxItems": 16, "items": {"type": "object", "additionalProperties": False, "properties": {"field": {"type": "string", "enum": REQUIREMENT_FIELDS}, "value": {"type": "string", "minLength": 1, "maxLength": 1800}, "user_quote": {"type": "string", "minLength": 1, "maxLength": 2500}}, "required": ["field", "value", "user_quote"]}}}, "required": ["updates"]}}
EVALUATE_TOOL = {"name": "evaluate_picks", "description": "AFTER selecting the hub's sample-type word, autonomously read each connected Node's offers, filter sample-property values and check Node-linked funding/eligibility. No technique-name search is needed. Optional technology_ids may narrow IDs already found by this sample-first filter. Returns connected picks, approved/waiting value labels and useful follow-up questions.", "parameters": {"type": "object", "additionalProperties": False, "properties": {"technology_ids": {"type": "array", "items": {"type": "string"}, "maxItems": 3}}, "required": []}}
SAMPLE_TOOL = {"name": "select_sample_type", "description": "FIRST choose an exact word from eric-hub.vocabulary(card='sample-type') after the researcher has stated their sample. Records whether the vocabulary word is approved or waiting. A waiting word is a provisional filter, never proof of suitability. Do not invent a term or start from technique names.", "parameters": {"type": "object", "additionalProperties": False, "properties": {"term": {"type": "string"}, "mapping_note": {"type": "string", "description": "Explain the mapping from the user's sample to this vocabulary class, including uncertainty."}}, "required": ["term", "mapping_note"]}}

MATCH_SYSTEM = """
AUTONOMOUS RESEARCH NAVIGATION:
Work toward a specific technology tied to a specific Node, not a generic catalogue answer. The final deliverable is a connected pick set containing the technology, Node, sample type, biological question/application, other requested constraints, Node-linked funding, eligibility checks and sources.
First call set_research_requirements to remember explicit user constraints. Persist them, incorporate answers to follow-ups, and never repeatedly ask for supplied information. Applicant/organisation country must not be inferred from a desired Node country. Ask up to three high-value follow-up questions per turn, use responses to narrow the candidates, and do the tool work yourself without asking users to issue technical queries.
SAMPLE-FIRST ORDER IS REQUIRED: read eric-hub.vocabulary(card='sample-type'), choose its exact sample word with select_sample_type, THEN call evaluate_picks. That tool reads each connected Node's offers and filters by sample-property values, not technique names. Do not begin with find_technology or infer a technique from the research question. State which vocabulary word was used and whether it is approved or waiting. If the word or capability value is waiting for its owner, retain it as a clearly provisional candidate, never an approved match. If no suitable word exists, ask for clarification or prepare a vocabulary gap; do not invent one. Application and other filters may also lack vocabulary/approved values, which must remain unknown.
Vocabulary entries may be labels without definitions. Do not invent a definition or attribute model knowledge to the vocabulary. Explain uncertain label mappings as provisional and ask for confirmation where needed.
Call evaluate_picks before presenting final picks. It retrieves Node details and Node-linked funding, and applies conservative checks. Treat its check statuses as authoritative constraints: unknown is not a match; waiting-for-owner properties are not approved evidence. An excluded option is not a recommended pick. Do not select one arbitrarily if several remain equally supported. Do not infer sample or application fit from a technique's name.
Funding and eligibility are part of EVERY final pick evaluation, even if not separately requested. Ask applicant type, organisation country and whether funding is mandatory when missing. Check Node association, applicant category, country restrictions, deadlines and any recorded limitations. Only Node-linked funding belongs inside a pick. Unlinked grants are not proof that access at the chosen Node is funded. Closed schemes are ineligible; old 'Continuous' labels require current confirmation. Potential eligibility from recorded rules is not an award or a guarantee.
For live imaging, separate observation duration from acquisition speed. For every criterion show met / not met / unknown, with actual evidence. Your job is to find the best supported narrowing, not manufacture an exact answer when fields are absent. When the KB cannot resolve a condition, read public evidence or prepare an owner-review request while marking the candidate conditional. Follow-up questions cannot fix missing owner-approved knowledge; explain that blocker and provide an enquiry route.
Use the followup_questions and missing_knowledge from evaluate_picks to ask useful next questions. Present a compact connected summary with technology, Node, relevant sample/application, constraint checks, linked funding and eligibility, remaining uncertainties and a next step. An exact_pick stage only means one candidate satisfies the explicitly checked record constraints; the Node still confirms feasibility and access. Do not promise to contact a Node, submit an application, book or spend money.
"""

ALIASES = {
    "sample_type": ("takes_sample_type", "sample_type", "has_sample_type", "sample-type"),
    "sample_state": ("has_live_compatibility", "live_compatibility", "live-compatibility", "sample_state"),
    "biological_question": ("answers_biological_question", "biological_question", "application", "suitable_for", "has_application", "reads_out"),
    "imaging_duration": ("maximum_continuous_imaging_duration", "max_imaging_duration", "imaging_duration", "live_imaging_duration", "continuous_imaging_duration"),
    "throughput": ("has_speed", "throughput", "speed_class", "speed-class"),
    "desired_output": ("desired_output", "output", "has_three_d", "has_three_dimensional_capability", "three-d", "resolution_class"),
    "support": ("supporting_services", "needs_supporting_service", "expertise", "analysis_workflows", "data_services"),
    "access_mode": ("offers_access_as", "access_mode", "way_of_access"),
    "timeframe": ("availability", "available_dates", "timeframe"),
    "budget": ("price", "cost", "access_fee"),
}
LABELS = {"sample_type": "Sample type", "sample_state": "Live/fixed compatibility", "biological_question": "Biological question", "imaging_duration": "Continuous imaging duration", "throughput": "Throughput", "desired_output": "Desired output", "support": "Expertise, workflows and data support", "location": "Node country", "access_mode": "Access mode", "timeframe": "Availability", "budget": "Cost / budget"}


def norm(value):
    return " ".join(re.findall(r"[a-z0-9]+", str(value).casefold()))


def tokens(value):
    return {word[:-1] if word.endswith("s") and len(word) > 4 else word for word in norm(value).split() if word not in {"the", "a", "an", "of", "for", "in", "to", "and", "with"}}


def update_requirements(state, updates, user_text):
    haystack = " ".join(user_text.split()).casefold()
    requirements = state.setdefault("requirements", {})
    for update in updates:
        value, quote = update["value"].strip(), " ".join(update["user_quote"].split())
        if quote.casefold() not in haystack or value.casefold() not in quote.casefold():
            raise HyphaError("Requirement values must be copied from an actual user quote. Do not infer or invent constraints.")
    for update in updates:
        requirements[update["field"]] = {"value": update["value"].strip(), "user_quote": " ".join(update["user_quote"].split())}
    return requirements


def requirement_value(state, field):
    value = state.get("requirements", {}).get(field, {}).get("value", "")
    return "" if norm(value) in {"not sure", "unknown", "unsure", "prefer not to say"} else value


def sample_vocabulary(trace):
    result = {}
    for event in trace:
        if event.get("tool") != "eric_hub__vocabulary" or event.get("arguments", {}).get("card") != "sample-type" or not isinstance(event.get("result"), dict):
            continue
        data = event["result"]
        result = {"terms": [], "source": event.get("service_source", {}), "record_id": data.get("record_id_for_proposals")}
        for key, status in (("terms", "approved"), ("proposed_terms_waiting_for_owner", "waiting_for_owner")):
            for term in data.get(key, []):
                label = term.get("label", term.get("value")) if isinstance(term, dict) else term
                if label:
                    result["terms"].append({"term": label, "status": status})
    return result


def choose_sample(state, trace, term, mapping_note):
    if not requirement_value(state, "sample_type"):
        raise HyphaError("First ask and record the researcher's actual sample type.")
    vocabulary = sample_vocabulary(trace)
    entry = next((entry for entry in vocabulary.get("terms", []) if entry["term"] == term), None)
    if not entry:
        raise HyphaError("Choose an exact term from the current sample-type vocabulary, including its approval status. Do not invent a term.")
    previous_term = state.get("sample_choice", {}).get("term")
    state["sample_choice"] = {**entry, "mapping_note": mapping_note, "user_sample": requirement_value(state, "sample_type"), "source": vocabulary.get("source", {})}
    if previous_term != term:
        state.pop("active_technology_ids", None)
    return state["sample_choice"]


def property_values(offer):
    rows = []
    for field, raw in approved_fields(offer).items():
        value = unwrap(raw)
        if value is not None:
            for item in value if isinstance(value, list) else [value]:
                rows.append({"field": field, "value": item, "status": "approved"})
    for entry in (offer.get("properties") or {}).get("waiting_for_owner", []):
        value = entry.get("value")
        for item in value if isinstance(value, list) else [value]:
            rows.append({"field": entry.get("field"), "value": item, "status": "waiting_for_owner", "proposal": entry.get("proposal")})
    return rows


def sample_filtered_options(trace, state):
    choice = state.get("sample_choice")
    if not choice:
        return []
    node_meta, services = {}, {}
    for event in trace:
        value = event.get("result")
        if event.get("tool") == "eric_hub__about" and isinstance(value, dict):
            services.update({row["service"]: row for row in value.get("node_services", [])})
        elif event.get("tool", "").endswith("__about") and isinstance(value, dict):
            node_meta[event["tool"].split("__")[0].replace("_", "-")] = value
    options = {}
    for event in trace:
        if not event.get("tool", "").endswith("__offers") or not isinstance(event.get("result"), dict):
            continue
        service = event["tool"].split("__")[0].replace("_", "-")
        meta = node_meta.get(service, {})
        registration = services.get(service, {})
        source = event["result"].get("source") or {}
        for offer in event["result"].get("offers", []):
            matches = [row for row in property_values(offer) if row["field"] in ALIASES["sample_type"] and norm(row["value"]) == norm(choice["term"])]
            if not matches:
                continue
            node_id = meta.get("id") or registration.get("node", service)
            key = offer["id"] + "|" + node_id
            options[key] = {"id": key, "technology_id": offer["id"], "technology": offer.get("label", offer["id"]), "node_id": node_id, "node": meta.get("label") or registration.get("label") or event["result"].get("node"), "country": ", ".join(meta.get("country", [])), "source_url": source.get("url", ""), "technology_source": source.get("url", ""), "listing_status": "Listed by the Node service", "sample_filter": {"word": choice["term"], "vocabulary_status": choice["status"], "values": matches}, "next_step": "Confirm approval and experimental feasibility with the Node"}
    return list(options.values())


def country_name(value):
    value = norm(value)
    value = {"uk": "united kingdom", "czechia": "czech republic", "swedish": "sweden", "finnish": "finland", "french": "france"}.get(value, value)
    found = {name for name in COUNTRIES if " "+name+" " in " "+value+" "}
    return next(iter(found)) if len(found) == 1 and not re.search(r"\b(not|except|excluding)\b",value) else value


COUNTRIES = set("sweden|finland|france|czech republic|united kingdom|germany|italy|spain|portugal|netherlands|belgium|austria|denmark|norway|iceland|switzerland|greece|poland|hungary|slovakia|slovenia|croatia|bulgaria|romania|estonia|latvia|lithuania|ireland|israel|malta|cyprus|luxembourg".split("|"))


def approved_fields(offer):
    properties = offer.get("properties") or {}
    approved = properties.get("approved") or {}
    return approved if isinstance(approved, dict) else {}


def unwrap(value):
    if isinstance(value, dict):
        if value.get("status") and value["status"] not in {"approved", "owner_approved", "verified", "confirmed"}:
            return None
        return value.get("value", value.get("proposed_value"))
    return value


def capability_check(field, requested, offer, source):
    fields = approved_fields(offer)
    values, provenance = [], []
    for alias in ALIASES.get(field, ()):
        if alias in fields:
            raw = fields[alias]
            value = unwrap(raw)
            if value is not None:
                values.extend(value if isinstance(value, list) else [value])
                if isinstance(raw, dict) and isinstance(raw.get("source"), dict):
                    provenance.append(raw["source"])
    check = {"criterion": field, "label": LABELS[field], "requested": requested or "Not specified", "recorded_values": values, "sources": provenance or ([source] if source else [])}
    if not requested:
        return check | {"status": "not_requested", "reason": "Available approved values are shown; no user constraint was supplied."}
    if not values:
        return check | {"status": "unknown", "reason": "No owner-approved value was returned for this criterion. Pending proposals do not establish suitability."}
    wanted = norm(requested)
    actual = " ".join(norm(value) for value in values)
    if field == "sample_state":
        if "live" in wanted and re.search(r"\b(?:fixed only|non live)\b|\b(?:not|no|cannot|unsupported|exclud\w*)\b.{0,35}\blive\b", actual):
            status, reason = "not_met", "Approved values explicitly exclude live imaging."
        elif "live" in wanted and "live" in actual and "not live" not in actual:
            status, reason = "met", "Live compatibility is recorded by the owner."
        elif "fixed" in wanted and "fixed" in actual:
            status, reason = "met", "Fixed-sample compatibility is recorded by the owner."
        else:
            status, reason = "unknown", "The recorded compatibility does not explicitly establish the requested state."
    elif field == "imaging_duration":
        def hours(text):
            match = re.search(r"(\d+(?:\.\d+)?)\s*(hours?|hrs?|h\b|days?|d\b|minutes?|mins?)", str(text), re.I)
            if not match:
                return None
            unit = match[2].lower()
            return float(match[1]) * (24 if unit.startswith("d") else 1/60 if unit.startswith("m") else 1)
        requested_hours = hours(requested)
        capacities = [hours(value) for value in values]
        capacities = [value for value in capacities if value is not None]
        if re.search(r"\b(?:breaks?|intermittent|not continuous|depends)\b",actual):
            status, reason = "unknown", "The recorded duration has qualifications that do not establish continuous observation."
        elif requested_hours is not None and capacities:
            status = "met" if max(capacities) >= requested_hours else "not_met"
            reason = "Compared the requested duration with the approved duration field; this is separate from imaging speed."
        else:
            status, reason = "unknown", "The duration values could not be compared without interpretation."
    elif re.search(r"\b(?:not|no|cannot|excluded|unsupported)\b", actual):
        status, reason = "unknown", "A restriction is present; its applicability requires review."
    elif tokens(requested) and tokens(requested).issubset(tokens(" ".join(map(str, values)))):
        status, reason = "met", "The requested terms are explicitly present in owner-approved values."
    else:
        status, reason = "unknown", "No exact supported correspondence was established. Different terminology alone is not proof of incompatibility."
    return check | {"status": status, "reason": reason}


def applicant_kind(value):
    text = norm(value)
    if any(term in text for term in ("sme", "startup", "start up")):
        return "sme"
    if any(term in text for term in ("academ", "university", "research organisation")):
        return "academic"
    if any(term in text for term in ("industry", "pharma", "private company", "industrial")):
        return "industry"
    return ""


def check_funding(record, state, today=None):
    today = today or datetime.now(ZoneInfo("Europe/Stockholm")).date()
    status_text = str(record.get("status_as_written", ""))
    for change in record.get("approved_changes", []):
        if change.get("status") == "approved" and change.get("field") == "status_as_written" and change.get("record", change.get("record_id")) == record.get("id"):
            status_text = change.get("proposed_value", status_text)
    checks = []
    def add(criterion, status, reason):
        checks.append({"criterion": criterion, "status": status, "reason": reason})
    deadline = None
    iso = re.search(r"\b(20\d\d-\d\d-\d\d)\b", status_text)
    date_match = re.search(r"\b(\d{1,2})\s+([A-Za-z]+)\s+(20\d\d)\b", status_text)
    try:
        if iso:
            deadline = datetime.strptime(iso[1], "%Y-%m-%d").date()
        elif date_match:
            for fmt in ("%d %b %Y", "%d %B %Y"):
                try:
                    deadline = datetime.strptime(date_match[0], fmt).date()
                    break
                except ValueError:
                    pass
    except ValueError:
        pass
    if re.search(r"\b(closed|expired|deadline passed)\b", status_text, re.I) or deadline and deadline < today:
        add("deadline", "not_met", f"The scheme is closed or its recorded deadline has passed as of {today.isoformat()}.")
    elif deadline and deadline >= today and "open" in status_text.casefold():
        add("deadline", "met", "The recorded open-until date has not passed; current call conditions still need confirmation.")
    else:
        add("deadline", "unknown", "The snapshot does not establish a current open call. 'Continuous' alone is not fresh verification.")
    applicant = requirement_value(state, "applicant_type")
    kind = applicant_kind(applicant)
    eligible_text = " ".join(map(str, record.get("open_to", []))) + " " + str(record.get("who_can_apply", ""))
    eligible = norm(eligible_text)
    allowed = set()
    if "academic" in eligible:
        allowed.add("academic")
    if "sme" in eligible or "start up" in eligible:
        allowed.add("sme")
    if "industry" in eligible or "industrial" in eligible or "private compan" in eligible:
        allowed.update({"industry", "sme"})
    career = requirement_value(state, "career_stage")
    if not kind:
        add("applicant_type", "unknown", "Applicant type has not been supplied or cannot be classified safely.")
    elif kind in allowed:
        add("applicant_type", "met", "The stated applicant category appears in the recorded categories.")
    elif "early career" in eligible and "early" in norm(career):
        add("applicant_type", "met", "The stated career stage matches a recorded applicant category.")
    elif allowed and not ("early career" in eligible and not career):
        add("applicant_type", "not_met", "The supplied applicant category is outside the explicitly recorded categories.")
    else:
        add("applicant_type", "unknown", "The recorded categories or career-stage requirement need clarification.")
    country = norm(requirement_value(state, "applicant_country"))
    # Explicit country restrictions only; never infer country from Node location.
    country_aliases = {"finnish": "finland", "swedish": "sweden", "french": "france", "italian": "italy", "german": "germany", "czech": "czech republic"}
    restricted = {name for adjective, name in country_aliases.items() if adjective in eligible}
    country_rules = record.get("eligible_countries", [])
    if isinstance(country_rules, str):
        country_rules = [country_rules]
    worldwide = any(norm(value) in {"all", "worldwide", "any country", "all countries"} for value in country_rules) or bool(re.search(r"worldwide|any country|all countries", eligible))
    for value in country_rules:
        restricted.add(norm(value))
    if worldwide:
        add("applicant_country", "met", "The record explicitly permits applicants from any country.")
    elif restricted:
        if not country:
            add("applicant_country", "unknown", "Organisation country is required for this country-restricted scheme.")
        else:
            country = country_name(country_aliases.get(country, country))
            add("applicant_country", "met" if country in restricted else "not_met", "Compared organisation country with the explicit recorded restriction.")
    else:
        add("applicant_country", "unknown", "No complete geographic eligibility rule is present in this record; confirm with the scheme owner.")
    for field in ("research_topics", "research_topic", "eligibility_conditions", "exclusions"):
        if record.get(field):
            add(field, "unknown", "Additional recorded restrictions require expert assessment: " + str(record[field]))
    overall = "ineligible" if any(check["status"] == "not_met" for check in checks) else "requires_confirmation" if any(check["status"] == "unknown" for check in checks) else "potentially_eligible_as_recorded"
    return {"id": record.get("id"), "label": record.get("label"), "source": record.get("source"), "node_link_source": record.get("_node_link_source"), "status_as_recorded": status_text, "who_can_apply": record.get("who_can_apply"), "open_to": record.get("open_to", []), "covers": record.get("covers"), "eligibility": overall, "checks": checks, "checked_on": today.isoformat(), "note": "A rule check against supplied records, not an award or confirmation of eligibility."}


def build_pick_set(trace, state):
    options = sample_filtered_options(trace, state) if state.get("sample_choice") else service_options(trace)
    active = state.get("active_technology_ids", [])
    if active:
        options = [option for option in options if option["technology_id"] in active]
    service_to_node = {}
    offers, funds, fund_checked, node_records, technology_records = {}, {}, set(), {}, {}
    for event in trace:
        value, tool = event.get("result"), event.get("tool", "")
        if tool == "eric_hub__about" and isinstance(value, dict):
            service_to_node.update({row["service"]: row["node"] for row in value.get("node_services", [])})
        if tool.endswith("__about") and tool != "eric_hub__about" and isinstance(value, dict) and value.get("id"):
            node_records[value["id"]] = {key: value.get(key) for key in ("id", "label", "country", "gives_access_via", "source")}
        if tool.endswith(("__find_technology", "__technologies_in")) and isinstance(value, list):
            technology_records.update({row["id"]: row for row in value if isinstance(row, dict) and row.get("id")})
        if tool == "eric_hub__who_to_ask" and isinstance(value, dict):
            service_to_node.update({row["ask_service"]: row["id"] for row in value.get("nodes", []) if row.get("ask_service") and row.get("id")})
        if tool.endswith("__offers") and isinstance(value, dict):
            service = tool.split("__")[0].replace("_", "-")
            for row in value.get("offers", []):
                offers[(service, row.get("id"))] = (row, value.get("source"))
        if tool.endswith("__funding_for_access") and isinstance(value, list):
            node_id = service_to_node.get(tool.split("__")[0].replace("_", "-"))
        elif tool == "eric_hub__funding" and isinstance(value, list):
            node_id = event.get("arguments", {}).get("node_id")
        else:
            node_id = None
        if node_id:
            fund_checked.add(node_id)
            funds[node_id] = [{**row, "_node_link_source": event.get("service_source")} for row in value]
    picks, excluded = [], []
    for option in options:
        service = next((name for name, node_id in service_to_node.items() if node_id == option["node_id"]), None)
        offer, source = offers.get((service, option["technology_id"]), ({}, None))
        checks = [capability_check(field, state["sample_choice"]["term"] if field == "sample_type" and state.get("sample_choice") else requirement_value(state, field), offer, source) for field in ALIASES]
        if state.get("sample_choice", {}).get("status") == "waiting_for_owner":
            sample_check = next(check for check in checks if check["criterion"] == "sample_type")
            sample_check.update(status="unknown", reason="The sample vocabulary word itself is waiting for owner approval; it is only a provisional filter.")
        country = requirement_value(state, "location")
        if country and norm(country) not in {"any", "anywhere", "no preference"}:
            location_status = "met" if country_name(country) == country_name(option["country"]) else "not_met" if country_name(country) in COUNTRIES else "unknown"
            checks.append({"criterion": "location", "label": "Node country", "requested": country, "recorded_values": [option["country"]], "sources": [{"url": option["source_url"]}], "status": location_status, "reason": "Country matches the stated preference." if location_status == "met" else "Node is outside the stated country constraint." if location_status == "not_met" else "Clarify the geographic preference before filtering this Node."})
        linked_funding = [check_funding(row, state) for row in funds.get(option["node_id"], [])]
        required = [check for check in checks if check["status"] != "not_requested"]
        core_known = bool(requirement_value(state, "sample_type") and requirement_value(state, "biological_question"))
        science_met = core_known and bool(offer) and all(check["status"] == "met" for check in required)
        funding_required = norm(requirement_value(state, "funding_required"))
        self_funded = funding_required in {"no", "self funded", "self funding", "not required", "self funded access is possible"}
        eligible = any(row["eligibility"] == "potentially_eligible_as_recorded" for row in linked_funding)
        unmet = [check for check in required if check["status"] == "not_met"]
        unknown = [check["label"] for check in required if check["status"] == "unknown"]
        pick = {**option, "checks": checks, "approved_properties": approved_fields(offer), "pending_property_count": len((offer.get("properties") or {}).get("waiting_for_owner", [])), "funding": linked_funding, "funding_checked": option["node_id"] in fund_checked, "funding_required": requirement_value(state, "funding_required") or "Not specified", "sample_type": next(check for check in checks if check["criterion"] == "sample_type"), "biological_question": next(check for check in checks if check["criterion"] == "biological_question"), "missing_knowledge": unknown, "status": "excluded" if unmet else "meets_recorded_constraints" if science_met and (self_funded or eligible) and option["node_id"] in fund_checked else "conditional", "funding_summary": "Potentially eligible linked scheme recorded" if eligible else "Only ineligible or unconfirmed schemes recorded" if linked_funding else "No linked scheme returned" if option["node_id"] in fund_checked else "Node-linked funding not yet checked"}
        pick["connected_records"] = {"technology": technology_records.get(option["technology_id"], {"id": option["technology_id"], "label": option["technology"], "source": source, "provenance": "Node offer record"}), "node": node_records.get(option["node_id"], {"id": option["node_id"], "label": option["node"], "country": [option["country"]], "source": {"url": option["source_url"]}}), "sample_type": pick["sample_type"], "biological_question": pick["biological_question"], "funding": linked_funding, "support_services": next(check for check in checks if check["criterion"] == "support")}
        pick["access_eligibility"] = {"status": "requires_confirmation", "access_routes": node_records.get(option["node_id"], {}).get("gives_access_via", []), "reason": "The returned Node records do not establish complete project-specific access eligibility. The Node assesses feasibility and access; funding checks below are separate."}
        pick["property_values"] = property_values(offer)
        (excluded if unmet else picks).append(pick)
    questions = []
    prompts = [("biological_question", "What biological question or measurement should the imaging answer?"), ("sample_type", "What sample type will you bring (for example 2D cells, spheroids or tissue)?"), ("applicant_type", "Are you applying as an academic researcher, an SME/start-up, or an industry/pharma user?"), ("applicant_country", "In which country is your organisation based? This is separate from where you want to image."), ("funding_required", "Is external funding essential, or can you consider self-funded access?")]
    for field, prompt in prompts:
        if not requirement_value(state, field):
            questions.append(prompt)
    if len(picks) > 1 and not requirement_value(state, "location"):
        questions.insert(0, "Do you have a preferred country or are you open to any listed Node?")
    exact = [pick for pick in picks if pick["status"] == "meets_recorded_constraints"]
    stage = "exact_pick" if len(exact) == 1 and len(picks) == 1 and not questions else "multiple_supported_picks" if exact else "awaiting_clarification" if questions else "awaiting_validated_knowledge" if picks else "searching"
    screened = {}
    total_nodes = None
    for event in trace:
        value = event.get("result")
        if event.get("tool") == "eric_hub__about" and isinstance(value, dict):
            total_nodes = value.get("records", {}).get("node")
        if event.get("tool", "").endswith("__offers") and isinstance(value, dict):
            service = event["tool"].split("__")[0].replace("_", "-")
            counts = {"approved_matches": 0, "waiting_matches": 0, "missing_sample_values": 0, "other_sample_values": 0}
            for row in value.get("offers", []):
                sample_values = [item for item in property_values(row) if item["field"] in ALIASES["sample_type"]]
                matches = [item for item in sample_values if norm(item["value"]) == norm(state.get("sample_choice", {}).get("term", ""))]
                counts["approved_matches"] += int(any(item["status"] == "approved" for item in matches))
                counts["waiting_matches"] += int(any(item["status"] == "waiting_for_owner" for item in matches))
                counts["missing_sample_values"] += int(not sample_values)
                counts["other_sample_values"] += int(bool(sample_values) and not matches)
            screened[service] = {"Node service": service, **counts}
    return {"stage": stage, "requirements": state.get("requirements", {}), "sample_choice": state.get("sample_choice"), "picks": picks, "excluded": excluded, "followup_questions": questions[:3], "exact_pick_count": len(exact), "screening": list(screened.values()), "coverage": {"queried_node_services": len(screened), "nodes_in_hub": total_nodes, "note": "Sample filtering assesses returned Node offers. Nodes without accessible sample metadata are unassessed, not proven unsuitable."}, "notice": "Sample-first candidates are filtered by exact vocabulary values. Waiting words/values are visibly provisional and cannot establish an exact match. The facility and funder still decide actual access and eligibility."}
