"""Read-only POC smoke check or a model-driven question from the terminal."""
import argparse
import json
import os
from pathlib import Path

from dotenv import load_dotenv

from navigator_agent.agent import Model, answer, configuration
from navigator_agent.hypha import HyphaKnowledge


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="Test live Hypha tools without an AI model key")
    parser.add_argument("--question", help="Ask a question using the configured model")
    parser.add_argument("--models", action="store_true", help="List exact model IDs from a configured OpenAI-compatible endpoint")
    args = parser.parse_args()
    load_dotenv(Path(__file__).with_name(".env"), override=True)
    if args.models:
        if not os.getenv("OPENAI_API_KEY") or not os.getenv("OPENAI_BASE_URL"):
            parser.error("Set OPENAI_API_KEY and OPENAI_BASE_URL in .env to list available model IDs.")
        with Model("openai", "model-list-only").client as client:
            for entry in client.models.list():
                print(entry.id)
        return
    kb = HyphaKnowledge()
    model = None
    try:
        tools = kb.discover()
        if args.check:
            hub = kb.call("eric_hub__about", {})
            hits = kb.call("eric_hub__find_technology", {"text": "high content"})
            hit = next(h for h in hits if h.get("abbreviation") == "HTM/HCS")
            nodes = kb.call("eric_hub__who_to_ask", {"technology_id": hit["id"], "country": "sweden"})
            offers = kb.call("node_sweden__offers", {"text": "high content"})
            funding = kb.call("eric_hub__funding", {"open_to": "sme"})
            assert nodes.get("nodes"), "No Swedish Node returned"
            assert any(o["id"] == hit["id"] for o in offers["offers"]), "Node did not confirm the technology"
            assert funding, "No funding records returned"
            print(json.dumps({"status": "PASS", "transport": "Hypha public HTTP tools", "tools": len(tools), "hub_note": hub.get("note"), "technology": hit, "nodes": nodes, "node_confirmation": offers, "funding_records": len(funding), "model_inference": "NOT TESTED: requires configured event credentials"}, indent=2))
        elif args.question:
            model = Model(*configuration())
            result = answer(args.question, kb, model)
            print(result["text"])
            print("\nService calls:", ", ".join(t["tool"] for t in result["trace"]))
            if result.get("drafts"):
                print("\nLocal proposals (not submitted):")
                print(json.dumps(result["drafts"], indent=2))
        else:
            parser.print_help()
    finally:
        kb.close()
        if model:
            model.close()


if __name__ == "__main__":
    main()
