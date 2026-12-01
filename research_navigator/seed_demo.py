"""Build clearly synthetic fixtures, never claim actual institutional approval."""
import json
from .knowledge_base import Store

def seed(directory):
    store = Store(directory)
    root = store.directory / 'public_sources'
    root.mkdir(exist_ok=True)
    status = 'verified_by_owner'
    def evidence(key, value, url):
        return {'source_url': url, 'evidence_quote': key + ': ' + json.dumps(value)}
    def base(id, name, values):
        url = 'demo://ai4access/' + id
        return dict(id=id, name=name + ' [synthetic demo]', source_url=url, approval_status=status,
            evidence={k: evidence(k, v, url) for k, v in values.items()})
    technologies = []
    for id, name, modality, goal, sample, fmt in [
        ('lattice', 'Lattice Light Sheet Microscopy', 'light microscopy', 'live development', 'live zebrafish embryos', 'OME-Zarr'),
        ('cryo', 'Cryo-EM', 'electron microscopy', 'protein structure', 'purified proteins', 'MRC')]:
        values = {'sample_type': sample, 'biological_applications': [goal], 'output_format': fmt}
        technologies.append(base(id, name, values) | dict(modality_category=modality, biological_applications=[goal], capabilities={'sample_type': sample, 'output_format': fmt}))
    nodes, sources = [], []
    for id, name, country, temperature in [('embl', 'Training Node A', 'Germany', '28.5C aquatic chamber'), ('sweden', 'Training Node B', 'Sweden', '28.5C aquatic chamber'), ('finland', 'Training Node C', 'Finland', '20C chamber')]:
        nodes.append(base(id, name, {'technology_ids': ['lattice']}) | dict(country=country, facilities=['Synthetic training facility'], technology_ids=['lattice'], capabilities={}))
        text = 'SYNTHETIC TRAINING REFERENCE - not an institutional capability claim.\n' + 'environmental_control: ' + json.dumps(temperature) + '\n'
        (root / (id + '.txt')).write_text(text, encoding='utf-8')
        sources.append({'entity_id': id, 'url': 'demo://ai4access/reference/' + id, 'path': id + '.txt'})
    workflows = [base('bigstitcher', 'Fiji BigStitcher', {'supported_modalities': ['light microscopy']}) | dict(supported_modalities=['light microscopy'], description='Synthetic modality compatibility for stitching demo.')]
    services = [base('omezarr', 'OME-Zarr data hosting', {'supported_formats': ['OME-Zarr']}) | dict(supported_formats=['OME-Zarr'], description='Synthetic hosting service; no real deposit or capacity guarantee.')]
    kb = dict(demo_notice='All records and approvals are SYNTHETIC fixtures. Not verified real-world service claims.', technologies=technologies, nodes=nodes, analysis_workflows=workflows, data_services=services,
        schema_fields=[dict(field_name=k, entity_type='Technology', data_type='string', description='Synthetic controlled vocabulary / format', approval_status=status) for k in ('sample_type', 'output_format')])
    store.write('kb.json', kb)
    store.write('sources.json', sources)
    store.write('pending_proposals.json', [])
    store.write('events.json', [])
    store.write('owners.json', {'demo-consortium-owner': ['schema'] + ['Node:' + n['id'] for n in nodes]})
    return store

if __name__ == '__main__':
    from .knowledge_base import DEFAULT_DATA
    seed(DEFAULT_DATA)
