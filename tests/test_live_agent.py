import pytest
import research_navigator.live_agent as agent
from research_navigator.schema import ExperimentRequest


class Source:
    base = 'https://hypha.aicell.io/ws-test'
    def __init__(self):
        self.calls = []
    def call(self, service, tool, **args):
        self.calls.append((service, tool, args))
        if tool == 'sample_types':
            return [{'term': 'Embryo', 'status': 'waiting for the hub', 'definition': 'embryos'}]
        if tool == 'find_by_sample':
            return {'results': [{'id': 'light-sheet', 'technology': 'Light sheet', 'evidence': {},
                'nodes': [{'node': node, 'service': service, 'sample_type': 'waiting for the Node',
                           'live_imaging': 'waiting for the Node'} for node, service in [('Sweden', 'node-sweden'), ('France', 'node-france')]]}]}
        return []


@pytest.fixture
def configured(monkeypatch):
    monkeypatch.setattr(agent, '_parse_problem_with_llm', lambda text: ExperimentRequest(
        biological_goal='live development', sample_type='live zebrafish embryos', raw_problem_text=text))
    monkeypatch.setattr(agent, 'choose_sample_word', lambda *args: {'term': 'Embryo', 'reason': 'Embryo definition matches.'})


def test_agent_reads_live_vocabulary_first_and_keeps_all_candidates(configured):
    source = Source()
    result = agent.run_live_agent('Image live zebrafish embryos at 28.5C', source=source)
    assert source.calls[0][1] == 'sample_types'
    assert source.calls[1][1] == 'find_by_sample'
    assert source.calls[1][2]['sample_type'] == 'Embryo'
    assert source.calls[1][2]['live'] == 'true'
    assert [row['node_service'] for row in result['candidates']] == ['node-france', 'node-sweden']
    assert result['sample_word']['status'] == 'waiting for the hub'
    assert not result['complete'] and result['model_used']
    assert result['access_portal_handoff'] is None
    assert any('temperature_celsius' in row for row in result['missing_requirements'])
    assert all(call[1] not in {'offers', 'propose_change', 'approve_proposal'} for call in source.calls)
    assert all(call[1] != 'funding' for call in source.calls)


def test_funding_only_uses_explicit_applicant(configured):
    source = Source()
    result = agent.run_live_agent('Image live zebrafish embryos', applicant='sme', source=source)
    assert ('eric-hub', 'funding', {'open_to': 'sme'}) in source.calls
    assert 'eligibility require' in result['funding_notice']


def test_unknown_sample_does_not_query_techniques(configured, monkeypatch):
    monkeypatch.setattr(agent, 'choose_sample_word', lambda *args: {'term': None, 'reason': 'Not enough detail'})
    source = Source()
    result = agent.run_live_agent('Unknown sample', source=source)
    assert result['status'] == 'needs_intake_details'
    assert len(source.calls) == 1


def test_model_failure_never_substitutes_a_demo(configured, monkeypatch):
    def failed(*args):
        raise RuntimeError('Model unavailable')
    monkeypatch.setattr(agent, '_parse_problem_with_llm', failed)
    with pytest.raises(RuntimeError, match='Model unavailable'):
        agent.run_live_agent('Image zebrafish', source=Source())
