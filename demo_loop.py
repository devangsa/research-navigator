"""Projector-friendly, offline Morning Fail -> Tonight Answer demonstration."""
import json
from tempfile import TemporaryDirectory

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from research_navigator.seed_demo import seed
from research_navigator.pathway_compiler import PathwayCompiler, parse_researcher_problem
from research_navigator.governance import Governance


def display_value(value):
    return 'Not specified / not verified' if value is None else (
        value if isinstance(value, str) else json.dumps(value, ensure_ascii=True))


def translation_panel(translation):
    table = Table.grid(padding=(0, 2))
    table.add_column(style='bold cyan')
    table.add_column()
    for label, value in (
        ('Biological problem', translation.biological_problem),
        ('Target scale', translation.target_scale),
        ('Phototoxicity constraint', translation.phototoxicity_constraint),
        ('Derived constraints', translation.derived_constraints),
        ('Recommended output format', translation.recommended_output_format),
    ):
        table.add_row(label, Text(display_value(value)))
    for rationale in translation.selection_rationale:
        table.add_row('Why this pathway?', Text(rationale))
    table.add_row('Interpretation', Text(translation.note))
    return Panel(table, title='Non-Specialist Problem Translation', border_style='cyan')


def cited_items(records):
    return Text('\n\n'.join(f'{r.name}\nsource_url: {r.source_url}' for r in records) or 'Not requested / no verified match')


def render_pathway(console, blueprint):
    table = Table(title='4-Pillar Experiment Pathway', expand=True, show_lines=True)
    for title in ('Technology', 'Qualifying Nodes [ERIC Fair]', 'Analysis Workflow', 'Data Service'):
        table.add_column(title, ratio=1, overflow='fold')
    for technology in blueprint.recommended_technologies:
        nodes = [r for r in blueprint.qualifying_nodes if technology.id in r.connected_ids]
        workflows = [r for r in blueprint.analysis_workflows if technology.id in r.connected_ids]
        services = [r for r in blueprint.data_services if technology.id in r.connected_ids]
        table.add_row(cited_items([technology]), cited_items(nodes), cited_items(workflows), cited_items(services))
    console.print(table)
    console.print('All qualifying Nodes are shown in deterministic ID order; no popularity ranking.', style='cyan')


def main(console=None):
    # Fixed upper width is readable on a projector and when redirected to a file.
    console = console or Console(width=132, highlight=False)
    console.print(Panel(Text('Research Navigator — Live Governance & Pathway Demo', justify='center', style='bold cyan'), border_style='cyan'))
    console.print(Panel('SYNTHETIC OFFLINE DEMO: simulated owners, capabilities and approvals. '
                        'demo:// citations are training references, not verified institutional claims. '
                        'No model call, portal submission or live service update occurs.', border_style='yellow'))
    with TemporaryDirectory(prefix='ai4access-') as directory:
        store = seed(directory)
        compiler = PathwayCompiler(store)
        problem_text = ('I need to track blood vessel formation in live zebrafish embryos over 24 hours '
                        'in a 28.5C aquatic chamber without phototoxicity, and host the 3D datasets.')
        request = parse_researcher_problem(problem_text, mode='demo')
        # Additional explicit constraints must be evidenced too. These are local,
        # clearly synthetic training references, not claims about real facilities.
        for source in store.read('sources.json'):
            path = store.directory / 'public_sources' / source['path']
            with path.open('a', encoding='utf-8') as stream:
                for key in ('live_imaging', 'duration_hours', 'phototoxicity_constraint'):
                    stream.write(key + ': ' + json.dumps(request.required_constraints[key]) + '\n')
        original_request = request.model_dump_json()
        nodes = {node.id: node.name for node in store.kb().nodes}

        console.rule('Stage 1: Morning Query — Blind Spot Detected', style='red')
        morning = compiler.compile_pathway(request, process_events=False)
        console.print(Panel(Text(f'Researcher problem: {problem_text}\n\n'
            f'Single-shot deterministic parser: biological_goal = {request.biological_goal}; '
            f'sample_type = {request.sample_type}.\n'
            f'Derived technical constraints: {json.dumps(request.required_constraints)}\n'
            f'Image analysis: {request.needs_image_analysis}; data hosting: {request.needs_data_hosting}.\n\n'
            f'Complete: {morning.complete} — no missing capability is guessed.'), border_style='red'))
        missing = Table(title='Missing schema fields / evidence', expand=True, show_lines=True)
        for title in ('Candidate Node / Entity', 'Missing Field', 'Evidence Gap'):
            missing.add_column(title, overflow='fold')
        for gap in morning.missing_gaps:
            missing.add_row(Text(nodes.get(gap.entity_id, gap.entity_id)), Text(gap.field_name), Text(gap.reason))
        console.print(missing)

        console.rule('Stage 2: Autonomous Acquisition — Background Worker', style='yellow')
        compiler.worker.drain()
        proposals = store.proposals()
        console.print('All extracted proposals: pending_owner_approval — not available for verified matching.', style='yellow')
        acquired = Table(title='Evidence-backed proposals (KB remains unchanged)', expand=True, show_lines=True)
        for title, ratio in (('Node', 2), ('Field', 2), ('Extracted Value', 2), ('Evidence Quote', 3), ('Source URL', 2), ('Status', 2)):
            acquired.add_column(title, ratio=ratio, overflow='fold', style='cyan' if title == 'Source URL' else None)
        for proposal in proposals:
            acquired.add_row(*[Text(value) for value in (
                nodes[proposal.gap.entity_id], proposal.gap.field_name, display_value(proposal.value),
                proposal.evidence.evidence_quote, proposal.evidence.source_url, proposal.approval_status)])
        console.print(acquired)

        console.rule('Stage 3: Node Owner Approval — ERIC Governance Gate', style='green')
        approvals = []
        for proposal in proposals:
            Governance(store).approve_proposal(proposal.id, 'demo-consortium-owner')
            approvals.append(f'{nodes[proposal.gap.entity_id]}: {display_value(proposal.value)} -> verified_by_owner')
        console.print(Panel(Text('\n'.join(approvals) + '\n\nThe truthful non-matching value "20C chamber" '
            'is also approved and stored accurately. It does not satisfy the requested 28.5C chamber.\n'
            'Reviewer: demo-consortium-owner (simulated schema + Node authority).'), border_style='green'))

        console.rule('Stage 4: Tonight Re-Query — Resolved 4-Pillar Pathway', style='green')
        tonight_request = parse_researcher_problem(problem_text, mode='demo')
        assert tonight_request == request
        tonight = compiler.compile_pathway(tonight_request)
        assert request.model_dump_json() == original_request
        assert tonight.complete
        assert [node.id for node in tonight.qualifying_nodes] == ['embl', 'sweden']
        console.print(f'Identical structured request • Complete: {tonight.complete}', style='bold green')
        console.print(translation_panel(tonight.problem_translation))
        render_pathway(console, tonight)
        handoff = tonight.access_portal_handoff
        portal = Table.grid(padding=(0, 2))
        portal.add_column(style='bold green')
        portal.add_column(overflow='fold')
        for label, key in (
            ('Portal', 'portal_url'), ('Technology IDs', 'selected_technology_ids'),
            ('All eligible Node IDs', 'eligible_node_ids'), ('Feasibility review required', 'technical_feasibility_check_required'),
            ('Funding / pathway leads to check', 'suggested_funding_programmes'),
            ('Funding status', 'funding_status'), ('Next action', 'next_action'), ('Submission status', 'submission_status'),
        ):
            portal.add_row(label, Text(display_value(handoff[key])))
        console.print(Panel(portal, title='Access Portal Pre-Fill Summary', border_style='green'))


if __name__ == '__main__':
    main()
