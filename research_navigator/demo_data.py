"""Isolated pre-reviewed training fixtures for the intake form, never live data."""
import json
from .seed_demo import seed
from .schema import ExperimentRequest
from .pathway_compiler import PathwayCompiler
from .governance import Governance

ZEBRAFISH_QUESTION = ('I need to track blood vessel formation in live zebrafish embryos over 24 hours '
    'in a 28.5C aquatic chamber without phototoxicity, and host the 3D datasets.')

def reviewed_training_store(directory):
    store = seed(directory)
    # Fixed training values independent of whatever the researcher later types.
    values = {'live_imaging': True, 'duration_hours': 24.0,
              'phototoxicity_constraint': 'without phototoxicity'}
    for source in store.read('sources.json'):
        path = store.directory / 'public_sources' / source['path']
        with path.open('a', encoding='utf-8') as stream:
            for key, value in values.items():
                stream.write(key + ': ' + json.dumps(value) + '\n')
    request = ExperimentRequest(biological_goal='live development', sample_type='live zebrafish embryos',
        required_constraints={'environmental_control': '28.5C aquatic chamber', **values})
    PathwayCompiler(store).compile_pathway(request)
    for proposal in store.proposals():
        Governance(store).approve_proposal(proposal.id, 'demo-consortium-owner')
    return store
