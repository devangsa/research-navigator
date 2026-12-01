"""Single-shot Access Portal intake form; no conversational state or chat UI."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import streamlit as st
from dotenv import load_dotenv

from research_navigator.demo_data import ZEBRAFISH_QUESTION, reviewed_training_store
from research_navigator.knowledge_base import Store
from research_navigator.pathway_compiler import PathwayCompiler, parse_researcher_problem
from research_navigator.live_agent import run_live_agent

load_dotenv(Path(__file__).with_name('.env'))
st.set_page_config(page_title='Research Navigator | Imaging pathway', page_icon='🔬', layout='wide')


def show_records(title, records):
    st.subheader(title)
    if not records:
        st.caption('No verified recommendation returned for this pillar.')
    for record in records:
        with st.container(border=True):
            st.markdown(f'**{record.name}**')
            st.caption(f'ID: {record.id} · Connected records: {", ".join(record.connected_ids)}')
            if record.source_url.startswith(('https://', 'http://')):
                st.link_button('View source', record.source_url)
            else:
                st.text(f'Source: {record.source_url}')
            with st.expander('Matched evidence'):
                for field, evidence in record.matched_capability_evidence.items():
                    st.text(f'{field}: {evidence.evidence_quote}')
                    st.caption(f'Source: {evidence.source_url}')

def show_live_result(result):
    st.divider()
    st.success('AI agent run completed using your configured model and live knowledge tools.')
    st.caption(f'Live source: {result["source_base"]}')
    st.subheader('What the agent understood')
    st.text(result['request']['raw_problem_text'])
    with st.expander('Extracted requirements'):
        st.json(result['request'])
    sample = result['sample_word']
    if sample:
        st.info(f'Sample word used: {sample["term"]} · Status: {sample.get("status", "unconfirmed")}')
        st.caption(sample.get('definition', ''))
    st.text(result['mapping_reason'])
    st.subheader('Technology and Node candidates')
    st.caption('All returned Node candidates are included. Waiting values are not verified capabilities.')
    if result['candidates']:
        st.table([{'Technology': row['technology'], 'Node': row['node'],
            'Sample status': row['sample_type_status'], 'Live status': row['live_imaging_status']}
            for row in result['candidates']])
        for technology_id in sorted({row['technology_id'] for row in result['candidates']}):
            row = next(row for row in result['candidates'] if row['technology_id'] == technology_id)
            with st.expander('Evidence: ' + row['technology']):
                for field, evidence in row['evidence'].items():
                    st.text(f'{field}: {evidence.get("quote", "No quote returned")}')
                    st.text('Source: ' + str(evidence.get('source', 'Not supplied')))
    st.subheader('What still needs confirmation')
    for gap in result['missing_requirements']:
        st.text('• ' + gap)
    if result.get('funding_as_written'):
        st.subheader('Funding source records')
        st.caption(result['funding_notice'])
        st.json(result['funding_as_written'])
    draft = result.get('access_enquiry_draft')
    if draft:
        st.subheader('Prepare an access enquiry')
        st.write('These are candidates for a feasibility discussion, not confirmed eligible services.')
        st.download_button('Download access enquiry draft', json.dumps(draft, indent=2),
            file_name='access-enquiry-draft.json', mime='application/json')
        st.link_button('Open Access Portal', draft['portal_url'])
        st.caption('Prepared locally. No fields are transferred or submitted automatically.')
    with st.expander('Agent activity and full owner evidence'):
        st.json(result['trace'])
        st.json(result.get('owner_evidence_and_proposals', {}))
    st.download_button('Download live agent result', json.dumps(result, indent=2),
        file_name='live-agent-result.json', mime='application/json')


def main():
    st.caption('Research service discovery')
    st.title('Find an imaging pathway')
    st.write('Give the AI agent one research task. It interprets the problem, reads live knowledge services and prepares sourced next steps.')
    st.caption('Live mode sends your question to your configured model and queries public knowledge services. '
               'Nothing is submitted to the Access Portal. Training modes use clearly labelled synthetic data.')
    if 'training_directory' not in st.session_state:
        directory = TemporaryDirectory(prefix='ai4access-form-')
        st.session_state.training_directory = directory
        st.session_state.training_store = reviewed_training_store(directory.name)
    with st.form('research_intake'):
        question = st.text_area('Your research question', value=ZEBRAFISH_QUESTION, height=145,
            max_chars=20000, help='Describe your sample, scientific goal and any temperature, duration or biosafety requirements.')
        dataset = st.selectbox('Knowledge base', ['Live AI agent · model + knowledge services', 'Reviewed training example (synthetic)', 'Current local knowledge base'])
        applicant = st.selectbox('Applicant type (for funding lookup)', ['Not specified', 'SME / start-up', 'Academic', 'Large company'])
        use_model = st.checkbox('Use AI parsing in local training modes too', value=False,
            help='Live AI agent mode always uses the configured model. This switch applies only to local modes.')
        submitted = st.form_submit_button('Find my pathway', type='primary')
    if submitted:
        st.session_state.pop('pathway_result', None)
        st.session_state.pop('live_agent_result', None)
        try:
            if dataset.startswith('Live'):
                categories = {'SME / start-up': 'sme', 'Academic': 'academic', 'Large company': 'large company'}
                with st.status('AI agent is working…', expanded=True) as progress:
                    def report(event):
                        st.write(event['stage'] + (': ' + event['tool'] if event.get('tool') else ''))
                    result = run_live_agent(question, applicant=categories.get(applicant), on_event=report)
                    st.session_state.live_agent_result = result
                    progress.update(label='AI agent finished', state='complete', expanded=False)
            else:
                with st.spinner('Extracting requirements and checking verified evidence…'):
                    request = parse_researcher_problem(question, mode='auto' if use_model else 'offline')
                    store = st.session_state.training_store if dataset.startswith('Reviewed') else Store()
                    blueprint = PathwayCompiler(store).compile_pathway(request)
                    with store.transaction():
                        pending = [p.model_dump() for p in store.proposals() if p.id in blueprint.pending_proposal_ids]
                    st.session_state.pathway_result = (request, blueprint, dataset, pending)
        except ValueError as error:
            st.error(str(error))
        except Exception as error:
            st.error(f'The agent could not finish ({type(error).__name__}). Check model credentials and live knowledge service availability. '
                     'No synthetic result has been substituted. You can explicitly select a local training mode.')
    if 'live_agent_result' in st.session_state:
        show_live_result(st.session_state.live_agent_result)
        return
    if 'pathway_result' not in st.session_state:
        st.info('Click Find my pathway to run the AI agent. For an offline demonstration, select Reviewed training example.')
        return
    request, blueprint, dataset, pending = st.session_state.pathway_result
    st.divider()
    st.caption(f'Results for: {dataset}')
    st.subheader('Your question → structured requirements')
    st.text(request.raw_problem_text or request.biological_goal)
    left, right = st.columns(2)
    left.metric('Biological goal', request.biological_goal)
    right.metric('Sample type', request.sample_type)
    if request.required_constraints:
        st.table([{'Requirement': key, 'Requested value': str(value)} for key, value in request.required_constraints.items()])
    st.caption(f'Image analysis: {request.needs_image_analysis} · Data hosting: {request.needs_data_hosting}. '
               'These are extracted requirements, not proof that a service supports them.')
    if request.sample_type == 'unspecified':
        st.info('The parser could not resolve a sample type. Edit the question with a specific sample description.')
    with st.expander('Inspect extracted request JSON'):
        st.json(request.model_dump())
    if blueprint.complete:
        st.success('Complete pathway found in this dataset. A Node must still assess technical feasibility.')
    else:
        st.warning('Pathway incomplete: missing or unmatched verified evidence prevents a complete recommendation.')
    if blueprint.missing_gaps:
        st.subheader('Evidence needed')
        st.table([{'Entity': gap.entity_id, 'Field': gap.field_name, 'Reason': gap.reason} for gap in blueprint.missing_gaps])
        st.caption(f'{len(pending)} cited proposals await owner approval. Unapproved values are excluded from matching.')
        if pending:
            with st.expander('Background curation proposals'):
                st.json(pending)
    translation = blueprint.problem_translation
    if translation:
        st.subheader('Why this pathway?')
        for rationale in translation.selection_rationale:
            st.text(rationale)
        st.caption(f'Recommended output format: {translation.recommended_output_format or "Not verified"}')
    columns = st.columns(2)
    with columns[0]:
        show_records('1 · Imaging technology', blueprint.recommended_technologies)
        show_records('3 · Analysis workflow', blueprint.analysis_workflows)
    with columns[1]:
        show_records('2 · Qualifying Nodes', blueprint.qualifying_nodes)
        st.caption('All qualifying Nodes are included, in deterministic ID order.')
        show_records('4 · Data services', blueprint.data_services)
    st.subheader('Access Portal pre-fill')
    handoff = blueprint.access_portal_handoff
    if handoff:
        st.write('Prepared locally. Download the summary and use it when discussing feasibility with the selected Nodes.')
        st.table([{'Field': key, 'Value': ', '.join(value) if isinstance(value, list) else str(value)} for key, value in handoff.items()])
        st.download_button('Download Access Portal pre-fill', json.dumps(handoff, indent=2),
            file_name='access-portal-prefill.json', mime='application/json')
        st.link_button('Open Access Portal', handoff['portal_url'])
        st.caption('Opening the portal does not automatically transfer or submit these fields. Funding labels are suggestions to check.')
    else:
        st.info('A pre-fill is available once the verified pathway is complete. Resolve missing evidence through owner review.')
    st.download_button('Download full pathway', blueprint.model_dump_json(indent=2),
        file_name='research-pathway.json', mime='application/json')


if __name__ == '__main__':
    main()
