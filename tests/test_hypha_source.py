import json
import pytest
from research_navigator.hypha_source import HyphaSource

def test_vocabulary_first_and_status_preserved():
    calls = []
    def transport(url):
        calls.append(url)
        if '/sample_types' in url:
            return json.dumps([{'term': 'Thick or 3D sample', 'definition': 'spheroids', 'status': 'waiting for the hub'}])
        if '/find_by_sample' in url:
            return json.dumps({'results': [{'nodes': [{'service': 'node-sweden', 'sample_type': 'waiting for the Node'}]}]})
        return '[]'
    snapshot = HyphaSource(transport=transport).discover('Thick or 3D sample')
    assert calls[0].endswith('/sample_types')
    assert 'sample_type=Thick+or+3D+sample' in calls[1]
    assert snapshot['sample_word']['status'] == 'waiting for the hub'
    assert snapshot['technique_and_where']['results'][0]['nodes'][0]['sample_type'] == 'waiting for the Node'
    assert all('/offers' not in call for call in calls)

def test_free_words_refused_before_technique_search():
    calls = []
    def transport(url):
        calls.append(url)
        return [{'term': 'Thick or 3D sample'}]
    with pytest.raises(ValueError, match='exact term'):
        HyphaSource(transport=transport).discover('spheroid')
    assert len(calls) == 1
