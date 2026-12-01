"""Researcher-facing service options and local handoff drafts. No external sends."""
from __future__ import annotations

PORTAL_URL = "https://www.eurobioimaging-access.eu/service"
PROPOSAL_URL = "https://www.eurobioimaging-access.eu/login"
HELP_URL = "https://www.eurobioimaging.eu/how-to-access/need-help/"
ACCESS_URL = "https://www.eurobioimaging-access.eu/about-us/how-to-access"
PROCESS_URL = "https://www.eurobioimaging.eu/how-to-access/"
FORM_URL = "https://www.eurobioimaging-access.eu/upload/Euro-BioImaging%20Access%20form%20questions%202024-06-05.pdf"
ANALYSIS_URL = "https://www.eurobioimaging.eu/image-data-services/image-analysis-services/"

BRIEF_FIELDS = {
    "title": "Project title", "goal": "Scientific goal / proposed work", "sample": "Sample or existing image data",
    "sample_state": "Sample state", "duration": "Imaging duration / time resolution",
    "scale": "Number of samples / conditions / compounds", "location": "Preferred location / access needs",
    "support": "Support requested", "affiliation": "Organisation type", "timeframe": "Preferred timing",
    "budget": "Budget / funding needs", "applicant_country": "Organisation country", "funding_required": "Funding requirement", "desired_output": "Desired output",
}

ACCESS_GUIDANCE = [
    {"topic": "Image analysis for existing data", "guidance": "Image analysis support can be requested with instrument access or as a standalone service for images acquired elsewhere. The documented examples include denoising, registration, segmentation and tracking. Discuss your data and desired output with the team to establish a suitable workflow and Node.", "source": {"name": "Euro-BioImaging: Image Analysis Services", "url": ANALYSIS_URL}},
    {"topic": "Consultation", "guidance": "Researchers who are unsure of technology or Node can request help with service selection. Node contacts are on their Node pages; the central team can advise on selection, funding and access.", "action_url": HELP_URL, "source": {"name": "Euro-BioImaging: Need help?", "url": HELP_URL}},
    {"topic": "Access proposal", "guidance": "Select technology and Node in the Access Portal and log in to complete a proposal. If undecided, the portal guidance permits the options 'I don’t know which technology' and 'Unknown Location'. Contacting the selected Node before applying is recommended.", "action_url": PROPOSAL_URL, "source": {"name": "Euro-BioImaging portal: How to access", "url": ACCESS_URL}},
    {"topic": "Feasibility and service provision", "guidance": "The selected Node confirms technical feasibility or helps develop a feasible plan. Service provision follows a granted access request and practical arrangements with the Node. Recommendations do not guarantee availability, costs, funding or acceptance.", "source": {"name": "Euro-BioImaging: User access process", "url": PROCESS_URL}},
    {"topic": "Preparation checklist", "guidance": "Prepare a project title and description, scientific question, proposed experiments or analysis, support needs, prior review and Node discussions, and hazards/ethics information as applicable. The linked form overview is dated 5 June 2024; current logged-in questions take precedence. Do not assume its funding calls or field requirements are current.", "source": {"name": "Public access-form overview (5 June 2024; form may change)", "url": FORM_URL}},
]
ACCESS_TOOL = {"name": "access_guidance", "description": "Read the curated official enquiry/access-process guidance and verified handoff links. Use before explaining how to enquire or apply. This is not a submission tool, not a quotation and not a knowledge-owner proposal.", "parameters": {"type": "object", "properties": {}, "additionalProperties": False}}

SERVICE_GUIDE_SYSTEM = """
RESEARCHER SERVICE JOURNEY:
You are AI4Access Research Navigator: a problem-driven, AI-guided single entry point to Euro-BioImaging technologies, expertise, analysis workflows and data services. Start with the scientific question, not a catalogue technique name. Help academic, pharma, industry and SME researchers move from research idea to a connected service pathway. Be helpful and specific, without invented capabilities, rankings, prices, funding promises or sales pressure.
Understand the scientific goal, sample or existing data, live/fixed state, duration, throughput, desired output, location/access preferences and relevant support needs. Ask at most THREE focused clarifying questions when they change the match. Do not make a user complete every field before helping. Do not repeat details already supplied. Even if a technique name is mentioned, establish the sample vocabulary word before the sample-first Node offer filtering.
Distinguish documented service listings from confirmed experimental suitability. For shortlisted options, explain the evidence-backed match, the Nodes that list them, and what the facility must confirm. If exact needs cannot be established, say so and offer a consultation route; do not end at 'no information'. Explain relevant analysis, training and experiment-design support only when documented.
For final connected picks check Node-linked funding and eligibility; ask for applicant type and organisation country if unclear. Never imply that services are always free, a user qualifies, a quote is agreed or an appointment is booked.
Call access_guidance before giving procedural enquiry/application instructions. End useful recommendations with a clear next step: discuss feasibility with a Node or Euro-BioImaging, or prepare a project summary and open the official access portal. Cite the supplied official guidance links. The UI provides editable local enquiry/access outlines and official links; these outlines are NOT official forms or submitted applications. No enquiry, email, application, booking, payment or purchase is sent by this agent.
An ACCESS PROPOSAL is the researcher's request for imaging services. A KNOWLEDGE PROPOSAL is an internal correction for an information owner. Never confuse them. When a researcher asks to prepare a proposal, default to the ACCESS request, not draft_proposal. Knowledge gap drafts may be prepared internally but keep their schemas/tool names out of the researcher answer unless explicitly requested. Describe unresolved matters as questions for the facility. For explicit acquisition/maintenance requests continue to explain local drafts and approval accurately.
"""


def service_options(trace):
    """List every hub-returned technology/Node pair, without ranking or inferred fit."""
    technologies, confirmed = {}, set()
    for event in trace:
        value = event.get("result")
        if event.get("tool", "").endswith(("__find_technology", "__technologies_in")):
            rows = value if isinstance(value, list) else value.get("technologies", []) if isinstance(value, dict) else []
            for row in rows:
                if isinstance(row, dict) and row.get("id"):
                    technologies[row["id"]] = row
        if event.get("tool", "").endswith("__offers") and isinstance(value, dict):
            service = event["tool"].split("__")[0].replace("_", "-")
            confirmed.update((service, offer.get("id")) for offer in value.get("offers", []))
    options = {}
    for event in trace:
        value = event.get("result")
        if event.get("tool") != "eric_hub__who_to_ask" or not isinstance(value, dict):
            continue
        technology_id = event.get("arguments", {}).get("technology_id", "")
        technology = technologies.get(technology_id, {})
        for node in value.get("nodes", []):
            key = technology_id + "|" + node.get("id", node.get("label", ""))
            options[key] = {
                "id": key, "technology_id": technology_id,
                "technology": technology.get("label") or value.get("technology", technology_id),
                "node": node.get("label", "Node"), "node_id": node.get("id", ""),
                "country": ", ".join(node.get("country", [])),
                "source_url": (node.get("source") or {}).get("url", ""),
                "technology_source": (technology.get("source") or {}).get("url", ""),
                "listing_status": "Also listed by the Node's service" if (node.get("ask_service"), technology_id) in confirmed else "Listed in the portal",
                "next_step": "Ask the facility to confirm suitability, availability and costs",
            }
    return list(options.values())


def brief_text(profile, research_notes=""):
    rows = []
    for field, label in BRIEF_FIELDS.items():
        value = profile.get(field, "")
        if isinstance(value, list):
            value = ", ".join(value)
        if value and value not in {"Not sure", "Prefer not to say"}:
            rows.append(f"{label}: {value}")
    if research_notes and not profile.get("goal"):
        rows.append("Researcher's description (verbatim):\n" + research_notes)
    return "\n".join(rows) or "[Add your scientific goal, sample and support needs.]"


def handoff_draft(profile, option=None, research_notes="", kind="enquiry"):
    title = profile.get("title") or "Imaging service enquiry"
    selection = "Technology and Node: not selected; please help identify an appropriate service."
    if option:
        selection = f"Service to discuss: {option['technology']}\nNode to discuss: {option['node']} ({option['country']})\nListing source: {option['source_url']}\nSuitability, availability and costs have not been confirmed."
    summary = brief_text(profile, research_notes)
    if kind == "proposal":
        return f"ACCESS PROPOSAL PREPARATION — LOCAL DRAFT, NOT SUBMITTED\n\nProject title: {title}\n\nPROJECT SUMMARY\n{summary}\n\nPOTENTIAL SERVICE / NODE\n{selection}\n\nTO COMPLETE OR CONFIRM IN THE OFFICIAL PORTAL\n- Scientific background, planned experiments/analysis and expected outcomes: [complete]\n- Principal investigator / supervisor and contact details: [complete in the portal]\n- Prior scientific review and previous Node discussions: [complete; do not assume approval]\n- Sample preparation, relevant hazards and ethics requirements: [complete as applicable]\n- Additional expertise, analysis, data handling or training: [confirm]\n- Funding eligibility, cost estimate and practical arrangements: [confirm with the team]\n\nThis outline is preparation, not the current official form. Login and review the current questions before submission. No service is booked and no funding or access is guaranteed.\nOfficial portal: {PROPOSAL_URL}\nAccess instructions: {ACCESS_URL}\nPublic form overview (5 June 2024; may be outdated): {FORM_URL}\n"
    return f"Subject: {title}\n\nDear Euro-BioImaging team,\n\nI would like advice on suitable imaging services for the following project.\n\n{summary}\n\n{selection}\n\nCould you help us confirm:\n- Which technology and facility fit the scientific goal and sample constraints?\n- What sample preparation, analysis support or training would be needed?\n- What availability, access arrangements and estimated costs should we plan for?\n- Are there relevant funding opportunities, and what eligibility information is needed?\n\nPlease advise on the next step toward an access proposal.\n\n[Add your name, affiliation and contact details before sending.]\n\nLOCAL DRAFT — NOT SENT\nConsultation route: {HELP_URL}\n"
