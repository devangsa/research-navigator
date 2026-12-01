"""Researcher matching and local handoff checks; no enquiry/application sends."""
import unittest

from navigator_agent.agent import answer
from navigator_agent.journey import ACCESS_URL, HELP_URL, PROPOSAL_URL, handoff_draft, service_options
from test_navigator import knowledge, ScriptedModel, call


class JourneyTests(unittest.TestCase):
    def test_shortlist_keeps_disconnected_nodes_and_separates_listing_from_confirmation(self):
        trace = [
            {"tool": "eric_hub__find_technology", "result": [{"id": "tech:lls", "label": "Lattice light-sheet", "source": {"url": "https://example.test/technology"}}]},
            {"tool": "eric_hub__who_to_ask", "arguments": {"technology_id": "tech:lls"}, "result": {"nodes": [{"id": "node:a", "label": "Connected Node", "country": ["Sweden"], "ask_service": "node-sweden", "source": {"url": "https://example.test/a"}}, {"id": "node:b", "label": "Other Node", "country": ["UK"], "ask_service": None, "source": {"url": "https://example.test/b"}}]}},
            {"tool": "node_sweden__offers", "result": {"offers": [{"id": "tech:lls"}]}},
        ]
        options = service_options(trace)
        self.assertEqual(len(options), 2)
        self.assertIn("Node's service", options[0]["listing_status"])
        self.assertEqual(options[1]["listing_status"], "Listed in the portal")
        self.assertIn("confirm", options[0]["next_step"])

    def test_enquiry_and_access_proposal_are_separate_unsent_editable_outlines(self):
        profile = {"goal": "Compare drug responses in spheroids", "duration": "48 hours", "support": ["Image acquisition", "Image analysis"]}
        enquiry = handoff_draft(profile)
        proposal = handoff_draft(profile, kind="proposal")
        self.assertIn("48 hours", enquiry)
        self.assertIn("Image analysis", enquiry)
        self.assertIn("NOT SENT", enquiry)
        self.assertIn(HELP_URL, enquiry)
        self.assertIn("NOT SUBMITTED", proposal)
        self.assertIn(PROPOSAL_URL, proposal)
        self.assertIn("[complete as applicable]", proposal)
        self.assertNotIn("owner_key", proposal)
        self.assertNotIn("draft_proposal", proposal)

    def test_unselected_technology_does_not_invent_a_node(self):
        draft = handoff_draft({}, research_notes="I have existing microscopy images")
        self.assertIn("not selected", draft)
        self.assertIn("I have existing microscopy images", draft)
        self.assertNotIn("Sweden", draft)

    def test_agent_has_sourced_access_guidance_without_submission(self):
        kb = knowledge()
        model = ScriptedModel([call("access_guidance"), (f"You can ask for advice [here]({HELP_URL}) and review the [access instructions]({ACCESS_URL}).", [], {})])
        try:
            result = answer("How can I enquire about a service?", kb, model)
            self.assertIn(HELP_URL, result["sources"])
            self.assertEqual(result["drafts"], [])
            self.assertEqual([e["tool"] for e in result["trace"]], ["eric_hub__about", "access_guidance"])
        finally:
            kb.close()

    def test_clarification_does_not_need_an_irrelevant_service_citation(self):
        kb = knowledge()
        model = ScriptedModel([("What is your sample, and what do you want to measure?", [], {})])
        try:
            result = answer("I need microscopy", kb, model)
            self.assertTrue(result["text"].endswith("?"))
            self.assertEqual(len(result["trace"]), 1)
        finally:
            kb.close()

    def test_generation_control_tokens_are_rewritten_before_display(self):
        kb = knowledge()
        model = ScriptedModel([("What is your sample? <|im_end|> duplicate answer", [], {"role": "assistant", "content": "What is your sample? <|im_end|> duplicate answer"}), ("What is your sample?", [], {})])
        try:
            result = answer("Help choose microscopy", kb, model)
            self.assertEqual(result["text"], "What is your sample?")
            self.assertNotIn("<|", result["text"])
        finally:
            kb.close()


if __name__ == "__main__":
    unittest.main()
