"""Offline transport/protocol checks. No keys, inference charges, or remote writes."""
import json
from pathlib import Path
import unittest

import httpx2
from anthropic import Anthropic
from openai import OpenAI

from navigator_agent.agent import Model, answer as run_answer
from navigator_agent.hypha import HyphaError, HyphaKnowledge, decode_result

EVIDENCE = Path(__file__).resolve().parents[1] / "research-navigator" / "evidence"
SOURCE = "https://www.eurobioimaging-access.eu/nodes/swedish-national-microscopy-infrastructure-nmi"
TECHSOURCE = "https://www.eurobioimaging-access.eu/service/high-throughput-microscopy-high-content-screening-htm-hcs"


def answer(*args, **kwargs):
    # These protocol/acquisition tests explicitly exercise the maintenance mode.
    kwargs.setdefault("navigation_state", {"sample_first_required": False})
    return run_answer(*args, **kwargs)


def knowledge(requests=None):
    def handle(request):
        if requests is not None:
            requests.append(request)
        path = request.url.path
        if path.endswith("/services/"):
            body = json.loads((EVIDENCE / "services.json").read_text())
        elif path.endswith("/about"):
            body = json.loads((EVIDENCE / "hub-about.json").read_text())
        elif path.endswith("/find_technology"):
            body = json.loads((EVIDENCE / "find-high-content.json").read_text())
        elif path.endswith("/structure"):
            body = json.loads((EVIDENCE / "structure.json").read_text())
        elif path.endswith("/proposals"):
            body = []
        elif path.endswith("/propose_change"):
            body = {"id": "offline-proposal", "status": "waiting"}
        elif path.endswith("/who_to_ask"):
            body = {"nodes": [{"label": "Swedish NMI", "ask_service": "node-sweden", "source": {"name": "Portal snapshot", "url": SOURCE}}]}
        elif path.endswith("/offers"):
            body = {"offers": [{"id": "tech:test", "label": "High content screening"}], "source": {"name": "Portal snapshot", "url": SOURCE}}
        else:
            raise AssertionError(f"Unexpected remote operation: {path}")
        # Match the real Hypha outer JSON + inner JSON string encoding.
        return httpx2.Response(200, json=json.dumps(body))
    return HyphaKnowledge(client=httpx2.Client(transport=httpx2.MockTransport(handle)))


class ScriptedModel:
    provider = "openai"
    add_results = Model.add_results

    def __init__(self, turns):
        self.turns, self.seen = iter(turns), []

    def turn(self, system, messages, tools):
        self.seen.append(json.loads(json.dumps(messages)))
        return next(self.turns)


def call(name, arguments=None):
    return ("", [{"id": "call1", "name": name, "arguments": arguments or {}}], {"role": "assistant", "content": "", "tool_calls": [{"id": "call1", "type": "function", "function": {"name": name, "arguments": json.dumps(arguments or {})}}]})


class NavigatorTests(unittest.TestCase):
    def test_decodes_double_encoded_json(self):
        self.assertEqual(decode_result(json.dumps(json.dumps({"ok": True}))), {"ok": True})

    def test_only_read_tools_exposed_and_bad_arguments_blocked(self):
        kb = knowledge()
        try:
            tools = kb.discover()
            self.assertEqual(len(tools), 24)
            self.assertFalse(any(t["method"] in {"decide", "propose_change"} for t in tools))
            for name, args in [("eric_hub__decide", {}), ("eric_hub__find_technology", {"text": "x", "owner_key": "fake"}), ("eric_hub__find_technology", None)]:
                with self.assertRaises(HyphaError):
                    kb.call(name, args)
        finally:
            kb.close()

    def test_multistep_lookup_retains_sources_and_tool_errors(self):
        kb = knowledge()
        model = ScriptedModel([
            call("eric_hub__find_technology", {"text": "high content"}),
            call("eric_hub__who_to_ask", {"technology_id": "tech:test", "country": "sweden"}),
            call("node_sweden__offers", {"text": "high content"}),
            call("eric_hub__decide", {}),
            (f"The demo lists Swedish NMI. [Portal]({SOURCE})", [], {}),
        ])
        try:
            result = answer("Where is high-content screening in Sweden?", kb, model)
            self.assertIn(SOURCE, result["sources"])
            self.assertEqual(len(result["trace"]), 5)
            self.assertIn("error", result["trace"][-1])
            self.assertIn("not an allowed", model.seen[-1][-1]["content"])
        finally:
            kb.close()

    def test_invented_citation_requires_rewrite(self):
        kb = knowledge()
        model = ScriptedModel([("[Made up](https://invented.example/)", [], {"role": "assistant", "content": "bad citation"}), ("The hub provides demo information. [Hub](https://hypha.aicell.io/ws-user-anonymouz-calm-behavior-76203131/services/eric-hub/about)", [], {})])
        try:
            result = answer("Unknown service?", kb, model)
            self.assertNotIn("invented.example", result["text"])
            self.assertIn("Rewrite", model.seen[-1][-1]["content"])
        finally:
            kb.close()

    def test_loop_is_bounded(self):
        kb = knowledge()
        try:
            result = answer("Keep looking", kb, ScriptedModel([call("eric_hub__about")]*5), max_calls=2)
            self.assertEqual(len(result["trace"]), 2)
            self.assertIn("limit", result["text"])
        finally:
            kb.close()

    def test_gap_draft_is_local_and_requires_structure_sources_and_owner(self):
        draft = {"owner": "eric-hub", "gap_type": "structure", "record_id": "structure", "field": "live-imaging-duration", "proposed_value": "Review adding a duration field; collect sourced values.", "reason": "A user asked for a duration the structure does not currently establish.", "evidence_urls": ["https://hypha.aicell.io/ws-user-anonymouz-calm-behavior-76203131/services/eric-hub/structure"]}
        model = ScriptedModel([
            call("draft_proposal", draft),
            call("eric_hub__structure"),
            call("draft_proposal", {**draft, "owner": "node-france"}),
            call("draft_proposal", draft),
            (f"Draft prepared, not submitted. [Structure]({draft['evidence_urls'][0]})", [], {}),
        ])
        kb = knowledge()
        try:
            result = answer("We need a duration field", kb, model)
            self.assertEqual(len(result["drafts"]), 1)
            self.assertIn("error", result["trace"][1])
            self.assertIn("error", result["trace"][3])
            self.assertEqual(result["drafts"][0]["status"], "draft_not_submitted")
        finally:
            kb.close()

    def test_explicit_submission_waits_for_owner(self):
        requests = []
        kb = knowledge(requests)
        try:
            kb.discover()
            evidence = {"quote": "An exact source passage", "retrieved_at": "2026-12-01T12:00:00+00:00", "sha256": "a"*64, "source_url": SOURCE, "status": "candidate_pending_owner_approval"}
            result = kb.submit_proposal({"owner": "eric-hub", "record_id": "fund:test", "field": "status", "proposed_value": "Review expiry", "reason": "Offline protocol test", "gap_type": "knowledge", "evidence_urls": [SOURCE], "evidence": [evidence]})
            self.assertEqual(result["status"], "waiting")
            sent = next(request for request in requests if request.url.path.endswith("/propose_change"))
            self.assertEqual(sent.method, "POST")
            payload = json.loads(sent.content)
            self.assertIn(evidence["quote"], payload["reason"])
            self.assertIn(evidence["sha256"], payload["reason"])
            self.assertNotIn("owner_key", payload)
            with self.assertRaises(HyphaError):
                kb.call("eric_hub__decide", {})
        finally:
            kb.close()

    def test_existing_proposal_is_not_submitted_again(self):
        sent = []
        draft = {"owner": "eric-hub", "record_id": "fund:test", "field": "status", "proposed_value": "Review expiry", "reason": "Evidence", "gap_type": "knowledge", "evidence_urls": [SOURCE]}
        def response(request):
            sent.append(request.url.path)
            if request.url.path.endswith("/services/"):
                value = json.loads((EVIDENCE / "services.json").read_text())
            elif request.url.path.endswith("/proposals"):
                value = [{"id": "p-existing", "record_id": draft["record_id"], "field": draft["field"], "proposed_value": draft["proposed_value"], "status": "waiting"}]
            else:
                raise AssertionError("Duplicate proposal attempted a write")
            return httpx2.Response(200, json=json.dumps(value))
        kb = HyphaKnowledge(client=httpx2.Client(transport=httpx2.MockTransport(response)))
        try:
            kb.discover()
            result = kb.submit_proposal(draft)
            self.assertTrue(result["duplicate"])
            self.assertFalse(any(p.endswith("/propose_change") for p in sent))
        finally:
            kb.close()

    def test_collection_gap_targets_a_known_structure_card(self):
        structure_url = "https://hypha.aicell.io/ws-user-anonymouz-calm-behavior-76203131/services/eric-hub/structure"
        draft = {"owner": "eric-hub", "gap_type": "knowledge", "record_id": "training-resource", "field": "catalogue_freshness", "proposed_value": "Review and collect current opportunities; do not infer availability.", "reason": "A collection-level review is requested.", "evidence_urls": [structure_url]}
        model = ScriptedModel([call("eric_hub__structure"), call("draft_proposal", draft), (f"Local draft only. [Structure]({structure_url})", [], {})])
        kb = knowledge()
        try:
            result = answer("Review the training catalogue", kb, model)
            self.assertEqual(len(result["drafts"]), 1)
            self.assertEqual(result["drafts"][0]["record_id"], "training-resource")
            self.assertEqual(result["trace"][1]["service_source"]["url"], structure_url)
            self.assertIn('"service_source"', model.seen[-1][-3]["content"])
        finally:
            kb.close()

    def test_both_real_sdks_complete_tool_roundtrip_with_mock_model(self):
        for provider in ("openai", "anthropic"):
            with self.subTest(provider=provider):
                requests = []
                def respond(request):
                    body = json.loads(request.content)
                    requests.append(body)
                    first = len(requests) == 1
                    if provider == "openai":
                        message = {"role": "assistant", "content": None, "tool_calls": [{"id": "c1", "type": "function", "function": {"name": "eric_hub__find_technology", "arguments": '{"text":"high content"}'}}]} if first else {"role": "assistant", "content": f"A demo technology record was returned. [Source]({TECHSOURCE})"}
                        response = {"id": "mock", "object": "chat.completion", "created": 0, "model": "test", "choices": [{"index": 0, "message": message, "finish_reason": "tool_calls" if first else "stop"}]}
                    else:
                        content = [{"type": "tool_use", "id": "c1", "name": "eric_hub__find_technology", "input": {"text": "high content"}}] if first else [{"type": "text", "text": f"A demo technology record was returned. [Source]({TECHSOURCE})"}]
                        response = {"id": "mock", "type": "message", "role": "assistant", "model": "test", "content": content, "stop_reason": "tool_use" if first else "end_turn", "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}}
                    return httpx2.Response(200, json=response)
                client = httpx2.Client(transport=httpx2.MockTransport(respond))
                sdk = OpenAI(api_key="offline-test-only", http_client=client) if provider == "openai" else Anthropic(api_key="offline-test-only", http_client=client)
                model, kb = Model(provider, "test", client=sdk), knowledge()
                try:
                    result = answer("Find high content", kb, model)
                    self.assertIn("record was returned", result["text"])
                    self.assertEqual(len(requests), 2)
                    self.assertEqual(len(result["trace"]), 2)
                    if provider == "openai":
                        self.assertEqual(requests[1]["messages"][-1]["role"], "tool")
                    else:
                        self.assertEqual(requests[1]["messages"][-1]["content"][0]["type"], "tool_result")
                finally:
                    model.close()
                    kb.close()


def test_problem_parser_offline_preserves_original_and_constraints(monkeypatch):
    from research_navigator.pathway_compiler import parse_researcher_problem
    monkeypatch.setenv('NAVIGATOR_PARSER_MODE', 'offline')
    text = ('I need to track blood vessel formation in live zebrafish embryos over 24 hours '
            'in a 28.5C aquatic chamber without phototoxicity, and host the 3D datasets.')
    request = parse_researcher_problem(text)
    assert request.biological_goal == 'live development'
    assert request.sample_type == 'live zebrafish embryos'
    assert request.raw_problem_text == text
    assert request.required_constraints == {
        'environmental_control': '28.5C aquatic chamber', 'live_imaging': True,
        'duration_hours': 24.0, 'phototoxicity_constraint': 'without phototoxicity'}
    assert request.needs_image_analysis and request.needs_data_hosting


def test_problem_parser_biosafety_temperature_and_opt_outs():
    from research_navigator.pathway_compiler import parse_researcher_problem
    result = parse_researcher_problem('Image spheroids at 37C under BSL-2, without image analysis and no data hosting.', mode='offline')
    assert result.sample_type == 'Thick or 3D sample'
    assert result.required_constraints == {'temperature_celsius': 37.0, 'biosafety_level': 'BSL-2'}
    assert not result.needs_image_analysis and not result.needs_data_hosting


def test_problem_parser_unknown_and_empty_input():
    import pytest
    from research_navigator.pathway_compiler import parse_researcher_problem
    text = 'Investigate an unspecified new specimen.'
    result = parse_researcher_problem(text, mode='demo')
    assert result.sample_type == 'unspecified' and result.biological_goal == text
    with pytest.raises(ValueError, match='non-empty'):
        parse_researcher_problem('   ')


def test_problem_parser_missing_key_does_not_call_model(monkeypatch):
    import research_navigator.pathway_compiler as compiler
    monkeypatch.setenv('NAVIGATOR_PARSER_MODE', 'auto')
    monkeypatch.delenv('OPENAI_API_KEY', raising=False)
    monkeypatch.delenv('ANTHROPIC_API_KEY', raising=False)
    def forbidden(*args):
        raise AssertionError('No model call should be attempted')
    monkeypatch.setattr(compiler, '_parse_problem_with_llm', forbidden)
    assert compiler.parse_researcher_problem('Image live zebrafish embryos').sample_type == 'live zebrafish embryos'


def test_problem_parser_provider_failure_and_demo_mode(monkeypatch):
    import research_navigator.pathway_compiler as compiler
    monkeypatch.setenv('MODEL_PROVIDER', 'openai')
    monkeypatch.setenv('MODEL_NAME', 'mock-model')
    monkeypatch.setenv('OPENAI_API_KEY', 'offline-test-key')
    calls = []
    def failed(*args):
        calls.append(args)
        raise RuntimeError('Offline provider')
    monkeypatch.setattr(compiler, '_parse_problem_with_llm', failed)
    text = 'Image live zebrafish embryos over 24h'
    assert compiler.parse_researcher_problem(text, mode='auto').required_constraints['duration_hours'] == 24
    assert len(calls) == 1
    compiler.parse_researcher_problem(text, mode='demo')
    assert len(calls) == 1


def test_problem_parser_strict_provider_wire_outputs(monkeypatch):
    from types import SimpleNamespace
    import research_navigator.pathway_compiler as compiler
    import navigator_agent.agent as provider_module
    text = 'Image live zebrafish embryos over 24h'
    for provider in ('openai', 'anthropic'):
        calls, closed = [], []
        payload = {'biological_goal': 'live development', 'sample_type': 'live zebrafish embryos',
            'required_constraints': {key: None for key in compiler.PARSER_CONSTRAINT_TYPES},
            'needs_image_analysis': True, 'needs_data_hosting': True, 'raw_problem_text': 'Model must not rewrite this'}
        def create(**kwargs):
            calls.append(kwargs)
            if provider == 'openai':
                return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(payload)))])
            return SimpleNamespace(content=[SimpleNamespace(type='tool_use', name='parse_experiment', input=payload)])
        client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)), messages=SimpleNamespace(create=create))
        monkeypatch.setattr(provider_module, 'configuration', lambda: (provider, 'mock'))
        monkeypatch.setattr(provider_module, 'Model', lambda *_: SimpleNamespace(client=client, close=lambda: closed.append(True)))
        result = compiler._parse_problem_with_llm(text)
        assert result.raw_problem_text == text and result.required_constraints == {}
        assert len(calls) == 1 and closed == [True]
        wire = calls[0]
        if provider == 'openai':
            schema = wire['response_format']['json_schema']
            assert schema['strict'] is True
            schema = schema['schema']
            assert len(wire['messages']) == 2
        else:
            assert wire['tools'][0]['strict'] is True
            schema = wire['tools'][0]['input_schema']
            assert len(wire['messages']) == 1
        assert schema['additionalProperties'] is False
        assert schema['required'] == list(schema['properties'])
        assert schema['properties']['required_constraints']['additionalProperties'] is False


def test_compile_pathway_from_text_complete_query(tmp_path, monkeypatch):
    from research_navigator.seed_demo import seed
    from research_navigator.hypha_service import compile_pathway_from_text, endpoints
    monkeypatch.setenv('NAVIGATOR_PARSER_MODE', 'offline')
    store = seed(tmp_path)
    text = 'Image purified proteins for protein structure, without image analysis and no data hosting.'
    # A verified fixture Node offers the matching existing Cryo-EM technology.
    kb = store.read('kb.json')
    kb['nodes'][0]['technology_ids'].append('cryo')
    kb['nodes'][0]['evidence']['technology_ids']['evidence_quote'] = 'Synthetic offers: lattice and cryo'
    store.write('kb.json', kb)
    result = compile_pathway_from_text(text, store=store)
    assert result['complete'] is True
    assert result['recommended_technologies'][0]['id'] == 'cryo'
    assert result['problem_translation']['biological_problem'] == text
    assert result['access_portal_handoff']['eligible_node_ids'] == ['embl']
    assert endpoints(store)['compile_pathway_from_text'](text) == result


def test_compile_pathway_from_text_gap_query(tmp_path, monkeypatch):
    from research_navigator.seed_demo import seed
    from research_navigator.hypha_service import endpoints
    monkeypatch.setenv('NAVIGATOR_PARSER_MODE', 'offline')
    store = seed(tmp_path)
    rpc = endpoints(store)
    text = 'Image live zebrafish embryos in a 28.5C aquatic chamber.'
    morning = rpc['compile_pathway_from_text'](text)
    assert morning['complete'] is False
    assert morning['access_portal_handoff'] is None
    assert {g['field_name'] for g in morning['missing_gaps']} == {'environmental_control', 'live_imaging'}
    assert len(morning['pending_proposal_ids']) == 3
    assert morning['qualifying_nodes'] == []
    assert rpc['compile_pathway_from_text'](text)['qualifying_nodes'] == []


if __name__ == "__main__":
    unittest.main()
