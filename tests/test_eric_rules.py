import pytest
from research_navigator.seed_demo import seed
from research_navigator.pathway_compiler import PathwayCompiler
from research_navigator.governance import Governance
from research_navigator.schema import ExperimentRequest
from research_navigator.hypha_service import endpoints

@pytest.fixture
def setup(tmp_path):
    store = seed(tmp_path)
    request = ExperimentRequest(biological_goal='live development', sample_type='live zebrafish embryos', required_constraints={'environmental_control': '28.5C aquatic chamber'})
    return store, PathwayCompiler(store), request

def approve_all(store):
    for proposal in store.proposals():
        if proposal.approval_status == 'pending_owner_approval':
            Governance(store).approve_proposal(proposal.id, 'demo-consortium-owner')

def test_missing_fields_trigger_cited_proposals(setup):
    store, compiler, request = setup
    before = store.read('kb.json')
    result = compiler.compile_pathway(request)
    assert len(result.missing_gaps) == 3
    assert len(result.pending_proposal_ids) == 3
    assert store.read('kb.json') == before
    assert all(p.evidence.source_url and p.evidence.evidence_quote for p in store.proposals())

def test_unapproved_values_never_leak(setup):
    store, compiler, request = setup
    compiler.compile_pathway(request)
    result = compiler.compile_pathway(request)
    assert not result.complete and not result.qualifying_nodes
    assert len(store.proposals()) == 3

def test_all_nodes_fair_and_every_pillar_sourced(setup):
    store, compiler, request = setup
    compiler.compile_pathway(request)
    approve_all(store)
    result = compiler.compile_pathway(request)
    assert result.complete
    assert [n.id for n in result.qualifying_nodes] == ['embl', 'sweden']
    for pillar in (result.recommended_technologies, result.qualifying_nodes, result.analysis_workflows, result.data_services):
        assert pillar
        assert all(r.source_url and r.matched_capability_evidence for r in pillar)

def test_owner_permissions_and_rejection(setup):
    store, compiler, request = setup
    compiler.compile_pathway(request)
    proposal = store.proposals()[0]
    with pytest.raises(PermissionError):
        Governance(store).approve_proposal(proposal.id, 'stranger')
    Governance(store).reject_proposal(proposal.id, 'demo-consortium-owner')
    assert not compiler.compile_pathway(request).qualifying_nodes

def test_remote_identity_cannot_be_spoofed(setup):
    store, compiler, request = setup
    compiler.compile_pathway(request)
    with pytest.raises(PermissionError):
        endpoints(store, remote=True)['approve_proposal'](store.proposals()[0].id, 'demo-consortium-owner', context={'user': {'id': 'someone-else', 'is_anonymous': False}})

def test_unverified_record_does_not_match(setup):
    store, compiler, request = setup
    compiler.compile_pathway(request)
    approve_all(store)
    kb = store.read('kb.json')
    kb['nodes'][0]['approval_status'] = 'pending_owner_approval'
    store.write('kb.json', kb)
    assert [n.id for n in compiler.compile_pathway(request).qualifying_nodes] == ['sweden']

def test_extractor_cannot_invent_evidence(setup):
    from research_navigator.acquisition_agent import AcquisitionAgent
    store, compiler, request = setup
    result = compiler.compile_pathway(request, process_events=False)
    worker = AcquisitionAgent(store, extractor=lambda *args: {'value': 'BSL-4', 'evidence_quote': 'Invented BSL-4 claim'})
    with store.transaction():
        assert worker.acquire(result.missing_gaps[0]) == []
    assert store.proposals() == []

def test_model_failure_falls_back_to_exact_reference(setup):
    from research_navigator.acquisition_agent import AcquisitionAgent
    store, compiler, request = setup
    gap = compiler.compile_pathway(request, process_events=False).missing_gaps[0]
    def broken(*args):
        raise RuntimeError('No model available')
    with store.transaction():
        proposals = AcquisitionAgent(store, extractor=broken).acquire(gap)
    assert len(proposals) == 1
    assert proposals[0].approval_status == 'pending_owner_approval'

def test_pending_schema_field_does_not_count(setup):
    store, compiler, request = setup
    compiler.compile_pathway(request)
    approve_all(store)
    kb = store.read('kb.json')
    next(f for f in kb['schema_fields'] if f['field_name'] == 'environmental_control')['approval_status'] = 'pending_owner_approval'
    store.write('kb.json', kb)
    result = compiler.compile_pathway(request)
    assert not result.complete and not result.qualifying_nodes and result.missing_gaps
