"""Background gap worker. Extracted public information is never self-approved."""
import hashlib
import json
import os
from pathlib import Path
from uuid import uuid4
from .schema import Evidence, SchemaFieldDefinition, SchemaGapProposal

class AcquisitionAgent:
    def __init__(self, store, extractor=None):
        self.store = store
        # Optional callable receives text + JSON schema; must return a JSON object.
        # Default is an exact deterministic parser for local reference documents.
        if extractor is None and os.getenv('NAVIGATOR_ACQUISITION_MODE', 'deterministic') == 'llm':
            from .llm_extractor import LLMExtractor
            extractor = LLMExtractor()
        self.extractor = extractor

    def enqueue(self, gaps):
        events = self.store.read('events.json', [])
        for gap in gaps:
            key = hashlib.sha256(gap.model_dump_json().encode()).hexdigest()
            if not any(e['id'] == key for e in events):
                events.append({'id': key, 'type': 'schema_gap', 'gap': gap.model_dump(), 'state': 'queued'})
        self.store.write('events.json', events)

    def acquire(self, gap):
        manifest = self.store.read('sources.json', [])
        proposals = self.store.proposals()
        existing = [p for p in proposals if p.gap == gap and p.approval_status != 'rejected']
        if existing:
            return existing
        created = []
        for source in manifest:
            if source['entity_id'] != gap.entity_id:
                continue
            if 'path' in source:
                root = (self.store.directory / 'public_sources').resolve()
                path = (root / source['path']).resolve()
                if not path.is_relative_to(root):
                    raise ValueError('Reference document escapes public_sources')
                text = path.read_text(encoding='utf-8')
            else:
                # Reuse the legacy public-only reader and its redirect/SSRF checks.
                from navigator_agent.acquire import PublicSourceReader
                reader = PublicSourceReader()
                try:
                    reader.allow_sources([source['url']])
                    document = reader.read(source['url'], focus=gap.field_name)
                    text = '\n'.join(block['text'] for block in document['blocks'])
                finally:
                    reader.close()
            fields = text.splitlines()
            extracted = None
            if self.extractor:
                try:
                    extracted = self.extractor(text, gap, SchemaGapProposal.model_json_schema())
                except Exception:
                    extracted = None  # Deterministic fallback, never fabricate a value.
            if extracted is None:
                for line in fields:
                    prefix = gap.field_name + ': '
                    if line.startswith(prefix):
                        try:
                            extracted = {'value': json.loads(line[len(prefix):]), 'evidence_quote': line}
                        except json.JSONDecodeError:
                            continue
                        break
            if not extracted:
                continue
            quote = extracted.get('evidence_quote', '')
            value = extracted.get('value')
            # Exact quotation and literal serialized value must both occur in evidence.
            literal = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
            if not quote or quote not in text or str(literal) not in quote:
                continue
            kind = 'boolean' if isinstance(value, bool) else 'number' if isinstance(value, (int, float)) else 'array' if isinstance(value, list) else 'string'
            proposal = SchemaGapProposal(id=str(uuid4()), gap=gap, value=value,
                evidence=Evidence(source_url=source['url'], evidence_quote=quote),
                field_definition=SchemaFieldDefinition(field_name=gap.field_name, entity_type=gap.entity_type,
                    data_type=kind, description='Extracted capability; requires owner review.', approval_status='pending_owner_approval'))
            proposals.append(proposal)
            created.append(proposal)
        self.store.write('pending_proposals.json', [p.model_dump() for p in proposals])
        return created

    def drain(self):
        from .schema import SchemaGap
        with self.store.transaction():
            events = self.store.read('events.json', [])
            for event in events:
                if event['state'] == 'queued':
                    try:
                        created = self.acquire(SchemaGap.model_validate(event['gap']))
                        event['state'] = 'proposed' if created else 'unresolved'
                        event.pop('error_type', None)
                    except (OSError, ValueError, RuntimeError) as error:
                        event['state'] = 'unresolved'
                        event['error_type'] = type(error).__name__
            self.store.write('events.json', events)

    def retry_unresolved(self):
        """Requeue after owners provide new sources, then drain in a worker process."""
        with self.store.transaction():
            events = self.store.read('events.json', [])
            for event in events:
                if event['state'] == 'unresolved':
                    event['state'] = 'queued'
            self.store.write('events.json', events)
        self.drain()

if __name__ == '__main__':
    from .knowledge_base import Store
    AcquisitionAgent(Store()).retry_unresolved()
