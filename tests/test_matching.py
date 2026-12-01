"""Sample-first connected matching, state and eligibility checks with synthetic KB data."""
from datetime import date
import json
from pathlib import Path
import unittest

import httpx2

from navigator_agent.agent import answer
from navigator_agent.hypha import DEFAULT_BASE, DISCOVERY_PAGE, HyphaError, HyphaKnowledge
from navigator_agent.matching import build_pick_set, check_funding, choose_sample, update_requirements, country_name, capability_check
from test_navigator import ScriptedModel, call

EVIDENCE = Path(__file__).resolve().parents[1] / "research-navigator/evidence"
NODES = {"node-sweden": ("node:sweden", "Swedish test Node", "Sweden"), "node-france": ("node:france", "French test Node", "France"), "node-czech-republic": ("node:czech", "Czech test Node", "Czech republic")}
TECH = "tech:synthetic-spheroid-method"


def fixture(waiting=False):
    requests = []
    def handle(request):
        requests.append(request)
        path = request.url.path
        service, method = path.split("/")[-2:]
        if path.endswith("/services/"):
            data = json.loads((EVIDENCE/"services.json").read_text())
        elif service == "eric-hub" and method == "about":
            data = {"records": {"node": 3}, "node_services": [{"node": node_id, "service": name, "label": label} for name, (node_id,label,_) in NODES.items()]}
        elif service == "eric-hub" and method == "vocabulary":
            data = {"card": "Sample type", "terms": [] if waiting else ["Spheroids"], "proposed_terms_waiting_for_owner": ["Spheroids"] if waiting else [], "record_id_for_proposals": "card:sample-type"}
        elif service in NODES and method == "about":
            node_id,label,country = NODES[service]
            data = {"id": node_id, "label": label, "country": [country], "gives_access_via": ["Euro-BioImaging"], "source": {"url": "https://www.eurobioimaging-access.eu/nodes/"+service}}
        elif service in NODES and method == "offers":
            values = {"takes_sample_type": "Spheroids", "biological_question": "Drug response", "has_live_compatibility": "Live imaging", "maximum_continuous_imaging_duration": "72 hours"}
            properties = {"approved": {} if waiting else values, "waiting_for_owner": [{"field": k,"value": v,"proposal": "synthetic-pending"} for k,v in values.items()] if waiting else []}
            data = {"node": NODES[service][1], "offers": [{"id": TECH,"label": "Synthetic method for tests", "properties": properties}], "source": {"url": "https://www.eurobioimaging-access.eu/nodes/"+service}}
        elif service in NODES and method == "funding_for_access":
            data = [{"id":"fund:synthetic", "label":"Synthetic future academic scheme", "open_to":["Academic researcher"], "who_can_apply":"Academic researchers", "eligible_countries":["all"], "status_as_written":"Open until 2099-12-31", "source":{"url":"https://www.eurobioimaging.eu/synthetic-test-only"}}]
        else:
            raise AssertionError("Unexpected lookup in sample-first test: "+path)
        return httpx2.Response(200,json=json.dumps(data))
    return HyphaKnowledge(client=httpx2.Client(transport=httpx2.MockTransport(handle))), requests


def research_model():
    fields = {"sample_type":"spheroids", "biological_question":"drug response", "sample_state":"live", "imaging_duration":"48 hours", "location":"Sweden", "applicant_type":"academic researcher", "applicant_country":"Sweden", "funding_required":"yes"}
    question = "; ".join(key+": "+value for key,value in fields.items())
    turns = [
        call("set_research_requirements", {"updates":[{"field":key,"value":value,"user_quote":key+": "+value} for key,value in fields.items()]}),
        call("eric_hub__vocabulary", {"card":"sample-type"}),
        call("select_sample_type", {"term":"Spheroids","mapping_note":"The user's sample matches the vocabulary word."}),
        call("evaluate_picks"),
        ("I used the Spheroids sample word and checked the connected records. [Vocabulary]("+DEFAULT_BASE+"/eric-hub/vocabulary?card=sample-type)", [], {}),
    ]
    return question, ScriptedModel(turns)


class MatchingTests(unittest.TestCase):
    def test_sample_first_fetches_every_node_and_returns_connected_pick(self):
        kb,requests = fixture()
        question,model = research_model()
        try:
            result = answer(question,kb,model)
            nav=result["navigation"]
            self.assertEqual(nav["sample_choice"]["term"],"Spheroids")
            self.assertEqual(nav["sample_choice"]["status"],"approved")
            self.assertEqual(nav["stage"],"exact_pick")
            self.assertEqual(len(nav["picks"]),1)
            self.assertEqual(len(nav["excluded"]),2)
            pick=nav["picks"][0]
            self.assertEqual(pick["node_id"],"node:sweden")
            self.assertEqual(pick["funding"][0]["eligibility"],"potentially_eligible_as_recorded")
            self.assertEqual(pick["sample_type"]["status"],"met")
            self.assertEqual(pick["biological_question"]["status"],"met")
            self.assertIn("support_services",pick["connected_records"])
            self.assertEqual(len([r for r in requests if r.url.path.endswith('/offers')]),3)
            self.assertFalse(any('find_technology' in r.url.path for r in requests))
            self.assertEqual(pick["access_eligibility"]["status"],"requires_confirmation")
        finally:kb.close()

    def test_waiting_word_and_values_stay_provisional(self):
        kb,_=fixture(waiting=True)
        question,model=research_model()
        try:
            result=answer(question,kb,model)
            nav=result["navigation"]
            self.assertEqual(nav["sample_choice"]["status"],"waiting_for_owner")
            self.assertEqual(nav["exact_pick_count"],0)
            self.assertTrue(all(p["status"]=="conditional" for p in nav["picks"]))
            self.assertEqual(nav["picks"][0]["sample_filter"]["values"][0]["status"],"waiting_for_owner")
            self.assertEqual(nav["picks"][0]["sample_type"]["recorded_values"],[])
        finally:kb.close()

    def test_multiple_conditional_candidates_are_not_arbitrarily_ranked(self):
        kb,_=fixture(waiting=True)
        question,model=research_model()
        turns=list(model.turns)
        turns[0][1][0]['arguments']['updates']=[update for update in turns[0][1][0]['arguments']['updates'] if update['field']!='location']
        turns[-1]=('The best match is the Swedish test Node. [Vocabulary]('+DEFAULT_BASE+'/eric-hub/vocabulary?card=sample-type)',[],{'role':'assistant','content':'The best match is the Swedish test Node.'})
        turns.append(('There are multiple conditional options; no unique match is established. [Vocabulary]('+DEFAULT_BASE+'/eric-hub/vocabulary?card=sample-type)',[],{}))
        try:
            result=answer(question,kb,ScriptedModel(turns))
            self.assertNotIn('best match',result['text'])
            self.assertEqual(len(result['navigation']['picks']),3)
        finally:kb.close()

    def test_cannot_invent_vocabulary_or_user_constraints(self):
        state={"requirements":{"sample_type":{"value":"spheroids","user_quote":"spheroids"}}}
        with self.assertRaises(HyphaError):
            update_requirements(state,[{"field":"applicant_country","value":"Finland","user_quote":"I work in Sweden"}],"I work in Sweden")
        with self.assertRaises(HyphaError):
            choose_sample(state,[],"Spheroids","guessed word")

    def test_country_phrases_filter_without_confusing_node_and_organisation(self):
        self.assertEqual(country_name('a Node in Sweden'),'sweden')
        self.assertEqual(country_name('based in Finland'),'finland')
        self.assertNotEqual(country_name('not Sweden'),'sweden')
        self.assertNotEqual(country_name('Sweden or France'),'sweden')

    def test_negated_and_qualified_capabilities_do_not_become_matches(self):
        offer={'properties':{'approved':{'has_live_compatibility':'Not suitable for live imaging','biological_question':'Not supported for drug response','maximum_continuous_imaging_duration':'48 hours with breaks'}}}
        self.assertEqual(capability_check('sample_state','live',offer,{})['status'],'not_met')
        self.assertNotEqual(capability_check('biological_question','drug response',offer,{})['status'],'met')
        self.assertNotEqual(capability_check('imaging_duration','48 hours',offer,{})['status'],'met')

    def test_deadlines_pending_overrides_and_organisation_country(self):
        state={"requirements":{"applicant_type":{"value":"SME"},"applicant_country":{"value":"Sweden"},"location":{"value":"Finland"}}}
        record={"id":"fund:fi","label":"Synthetic Finnish scheme","open_to":["Finnish SMEs"],"who_can_apply":"Finnish SMEs","status_as_written":"Continuous"}
        checked=check_funding(record,state,today=date(2026,12,1))
        self.assertEqual(checked["eligibility"],"ineligible")
        self.assertEqual(next(c for c in checked["checks"] if c["criterion"]=="applicant_country")["status"],"not_met")
        record.update(status_as_written="Open until 13 Nov 2026",approved_changes=[{"record":"fund:fi","field":"status_as_written","proposed_value":"Open until 2099-12-31","status":"waiting"}])
        self.assertEqual(check_funding(record,state,today=date(2026,12,1))["checks"][0]["status"],"not_met")

    def test_unlinked_funding_is_not_attached_to_a_pick(self):
        kb,_=fixture()
        question,model=research_model()
        try:
            result=answer(question,kb,model)
            trace=[e for e in result["trace"] if not e["tool"].endswith('funding_for_access') and e['tool']!='evaluate_picks']
            trace.append({"tool":"eric_hub__funding","arguments":{"open_to":"academic"},"result":[{"id":"fund:unlinked","label":"Not connected to Node"}]})
            nav=build_pick_set(trace,result["navigation_state"])
            self.assertEqual(nav["picks"][0]["funding"],[])
            self.assertFalse(nav["picks"][0]["funding_checked"])
        finally:kb.close()

    def test_followup_state_retains_constraints_without_reasking(self):
        kb,_=fixture()
        question,model=research_model()
        try:
            first=answer(question,kb,model)
            second=answer("The funding preference is still yes.",kb,ScriptedModel([call('evaluate_picks'),('I retained your constraints. [Node]('+DEFAULT_BASE+'/node-sweden/about)',[],{})]),navigation_state=first['navigation_state'])
            self.assertEqual(second['navigation_state']['requirements']['sample_type']['value'],'spheroids')
            self.assertEqual(second['navigation']['followup_questions'],[])
        finally:kb.close()

    def test_technology_name_search_is_blocked_before_sample_filtering(self):
        kb,_=fixture()
        try:
            model=ScriptedModel([call('eric_hub__find_technology',{'text':'confocal'}),('What is your sample?',[],{})])
            result=answer('Help me find imaging',kb,model)
            self.assertIn('error',result['trace'][1])
        finally:kb.close()

    def test_reconnects_only_to_explicit_poc_base(self):
        def handle(request):
            url=str(request.url)
            if url==DISCOVERY_PAGE:
                return httpx2.Response(200,text='const BASE = "https://hypha.aicell.io/ws-synthetic-current";')
            if '/ws-synthetic-current/services/' in url:
                return httpx2.Response(200,json=json.loads((EVIDENCE/'services.json').read_text()))
            return httpx2.Response(200,json=[])
        kb=HyphaKnowledge(client=httpx2.Client(transport=httpx2.MockTransport(handle)))
        try:
            kb.discover()
            self.assertEqual(kb.base_url,'https://hypha.aicell.io/ws-synthetic-current/services')
            self.assertIsNotNone(kb.connection_notice)
            with self.assertRaises(HyphaError):
                kb.submit_proposal({'service_base_url':DEFAULT_BASE,'owner':'eric-hub'})
        finally:kb.close()


if __name__=='__main__':unittest.main()
