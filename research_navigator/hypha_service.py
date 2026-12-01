"""Stateless structured RPC; no chatbot and no conversation history."""
import argparse
import asyncio
import json
import os
from .knowledge_base import Store
from .pathway_compiler import PathwayCompiler, parse_researcher_problem
from .governance import Governance

def compile_pathway_from_text(problem_text: str, *, store=None):
    """One text intake -> one structured request -> deterministic blueprint."""
    request = parse_researcher_problem(problem_text)
    return PathwayCompiler(store).compile_pathway(request).model_dump()

def endpoints(store=None, remote=False):
    store = store or Store()
    compiler, governance = PathwayCompiler(store), Governance(store)
    def compile_pathway(request, context=None):
        return compiler.compile_pathway(request).model_dump()
    def from_text(problem_text, context=None):
        return compile_pathway_from_text(problem_text, store=store)
    def run_agent(problem_text, applicant=None, context=None):
        from .live_agent import run_live_agent
        return run_live_agent(problem_text, applicant=applicant)
    def list_pending_proposals(context=None):
        with store.transaction():
            return [p.model_dump() for p in store.proposals() if p.approval_status == 'pending_owner_approval']
    def approve_proposal(proposal_id, reviewer_id, edits=None, context=None):
        if remote:
            user = (context or {}).get('user', {})
            if user.get('is_anonymous', True) or user.get('id') != reviewer_id:
                raise PermissionError('Authenticated reviewer identity must match reviewer_id')
        return governance.approve_proposal(proposal_id, reviewer_id, edits).model_dump()
    def get_kb_stats(context=None):
        with store.transaction():
            kb = store.kb()
            return {key: len(getattr(kb, key)) for key in ('technologies', 'nodes', 'analysis_workflows', 'data_services', 'schema_fields')} | {'notice': kb.demo_notice}
    return dict(compile_pathway=compile_pathway, compile_pathway_from_text=from_text, run_live_agent=run_agent,
        list_pending_proposals=list_pending_proposals, approve_proposal=approve_proposal, get_kb_stats=get_kb_stats)

async def serve(url, workspace=None):
    from hypha_rpc import connect_to_server
    config = {'server_url': url}
    if workspace:
        config['workspace'] = workspace
    if os.getenv('HYPHA_TOKEN'):
        config['token'] = os.environ['HYPHA_TOKEN']
    server = await connect_to_server(config)
    await server.register_service({'id': 'ai4access-navigator', 'name': 'Research Pathway Compiler',
        'config': {'visibility': 'protected', 'require_context': True}, **endpoints(remote=True)})
    print('Registered protected ai4access-navigator service; owner review requires authenticated identity.')
    await asyncio.Event().wait()

def main():
    from dotenv import load_dotenv
    load_dotenv()
    parser = argparse.ArgumentParser()
    parser.add_argument('--server-url', default=os.getenv('HYPHA_SERVER_URL'))
    parser.add_argument('--workspace', default=os.getenv('HYPHA_WORKSPACE'))
    parser.add_argument('--request', help='Path to a structured ExperimentRequest JSON file')
    parser.add_argument('--problem-text', help='Single plain-language portal intake (no conversation history)')
    args = parser.parse_args()
    if args.server_url:
        asyncio.run(serve(args.server_url, args.workspace))
    elif args.problem_text:
        print(json.dumps(compile_pathway_from_text(args.problem_text), indent=2))
    elif args.request:
        with open(args.request, encoding='utf-8') as stream:
            print(json.dumps(endpoints()['compile_pathway'](json.load(stream)), indent=2))
    else:
        print(json.dumps(endpoints()['get_kb_stats'](), indent=2))

if __name__ == '__main__':
    main()
