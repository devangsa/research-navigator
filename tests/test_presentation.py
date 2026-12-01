from io import StringIO

import pytest
from rich.console import Console

from research_navigator.governance import Governance
from research_navigator.pathway_compiler import PathwayCompiler
from research_navigator.schema import ExperimentRequest, PathwayBlueprint
from research_navigator.seed_demo import seed


def resolved(tmp_path, goal='live development', sample='live zebrafish embryos'):
    store = seed(tmp_path)
    # Synthetic test vocabulary enables thematic goals without changing the matcher.
    kb = store.read('kb.json')
    technology = kb['technologies'][0]
    technology['biological_applications'] = [goal]
    technology['capabilities']['sample_type'] = sample
    technology['evidence']['biological_applications']['evidence_quote'] = goal
    technology['evidence']['sample_type']['evidence_quote'] = sample
    store.write('kb.json', kb)
    request = ExperimentRequest(biological_goal=goal, sample_type=sample,
        required_constraints={'environmental_control': '28.5C aquatic chamber'})
    compiler = PathwayCompiler(store)
    morning = compiler.compile_pathway(request)
    for proposal in store.proposals():
        Governance(store).approve_proposal(proposal.id, 'demo-consortium-owner')
    return store, compiler, request, morning


def test_translation_and_handoff_preserve_verified_matches(tmp_path):
    _, compiler, request, morning = resolved(tmp_path)
    assert morning.access_portal_handoff is None
    assert morning.problem_translation.recommended_output_format is None
    result = compiler.compile_pathway(request)
    translation = result.problem_translation
    assert translation.derived_constraints == request.required_constraints
    assert translation.target_scale is None
    assert translation.phototoxicity_constraint is None
    assert translation.recommended_output_format == 'OME-Zarr'
    assert translation.evidence['lattice.output_format'].source_url
    handoff = result.access_portal_handoff
    assert handoff['portal_url'] == 'https://www.eurobioimaging-access.eu/'
    assert handoff['eligible_node_ids'] == ['embl', 'sweden']
    assert handoff['selected_technology_ids'] == ['lattice']
    assert handoff['technical_feasibility_check_required'] is True
    assert 'not submitted' in handoff['submission_status']


@pytest.mark.parametrize(('goal', 'sample', 'expected'), [
    ('oncology', 'tumour spheroids', 'canSERV'),
    ('pathogen imaging', 'infected cells', 'ISIDORe'),
    ('growth', 'plant roots', 'AgroSERV'),
])
def test_thematic_funding_suggestions_only(tmp_path, goal, sample, expected):
    _, compiler, request, _ = resolved(tmp_path, goal, sample)
    handoff = compiler.compile_pathway(request).access_portal_handoff
    assert expected in handoff['suggested_funding_programmes']
    assert 'not verified open calls or eligibility decisions' in handoff['funding_status']


def test_no_guessing_from_plain_goal_or_unverified_metadata(tmp_path):
    store, compiler, request, _ = resolved(tmp_path, goal='Track vessels without phototoxicity')
    kb = store.read('kb.json')
    kb['technologies'][0]['capabilities']['target_scale'] = 'invented scale'
    store.write('kb.json', kb)
    result = compiler.compile_pathway(request)
    assert result.problem_translation.target_scale is None
    assert 'requested; not independently verified' in result.problem_translation.phototoxicity_constraint
    assert result.problem_translation.derived_constraints == request.required_constraints


def test_backwards_compatible_optional_blocks():
    blueprint = PathwayBlueprint(sample_type_used='sample')
    assert blueprint.problem_translation is None
    assert blueprint.access_portal_handoff is None


def test_demo_renders_four_stages_and_citations():
    from demo_loop import main
    stream = StringIO()
    main(Console(file=stream, width=160, color_system=None))
    output = stream.getvalue()
    for fragment in ('Stage 1:', 'Stage 2:', 'Stage 3:', 'Stage 4:',
                     '20C chamber', 'source_url:', 'Non-Specialist Problem Translation',
                     'Access Portal Pre-Fill Summary', 'pending_owner_approval', 'Complete: True'):
        assert fragment in output
