from .knowledge_base import Store
from .schema import SchemaGapProposal

class Governance:
    def __init__(self, store=None):
        self.store = store or Store()

    def approve_proposal(self, proposal_id, reviewer_id, edits=None):
        return self._review(proposal_id, reviewer_id, edits, True)

    def reject_proposal(self, proposal_id, reviewer_id):
        return self._review(proposal_id, reviewer_id, None, False)

    def _review(self, proposal_id, reviewer_id, edits, approve):
        with self.store.transaction():
            proposals = self.store.proposals()
            proposal = next((p for p in proposals if p.id == proposal_id), None)
            if proposal is None:
                raise KeyError(proposal_id)
            if proposal.approval_status != 'pending_owner_approval':
                raise ValueError('Proposal has already been reviewed')
            owners = self.store.read('owners.json', {})
            permissions = owners.get(reviewer_id, [])
            scope = proposal.gap.entity_type + ':' + proposal.gap.entity_id
            if scope not in permissions:
                raise PermissionError('Reviewer does not own this record')
            kb = self.store.kb()
            definition = next((f for f in kb.schema_fields if f.entity_type == proposal.gap.entity_type and f.field_name == proposal.gap.field_name and f.approval_status == 'verified_by_owner'), None)
            if approve:
                if definition is None and 'schema' not in permissions:
                    raise PermissionError('A schema owner must approve a new field')
                if edits:
                    if set(edits) - {'value', 'evidence', 'field_definition'}:
                        raise ValueError('Only value, evidence, and field_definition may be edited')
                    proposal = SchemaGapProposal.model_validate(proposal.model_dump() | edits)
                field = proposal.field_definition
                if (field.entity_type, field.field_name) != (proposal.gap.entity_type, proposal.gap.field_name):
                    raise ValueError('Field definition must match the gap')
                value = proposal.value
                data_type = definition.data_type if definition else field.data_type
                valid = {'string': isinstance(value, str), 'number': type(value) in (float, int), 'boolean': type(value) is bool, 'array': isinstance(value, list)}[data_type]
                if not valid:
                    raise ValueError('Value does not match the approved field type')
                records = kb.nodes if proposal.gap.entity_type == 'Node' else kb.technologies
                record = next(r for r in records if r.id == proposal.gap.entity_id)
                # Approval of a capability cannot silently approve an entire pending record.
                if record.approval_status != 'verified_by_owner':
                    raise ValueError('Record itself requires separate owner verification')
                record.capabilities[field.field_name] = value
                record.evidence[field.field_name] = proposal.evidence
                if definition is None:
                    kb.schema_fields = [f for f in kb.schema_fields if (f.entity_type, f.field_name) != (field.entity_type, field.field_name)]
                    kb.schema_fields.append(field.model_copy(update={'approval_status': 'verified_by_owner'}))
            proposal.approval_status = 'verified_by_owner' if approve else 'rejected'
            proposal.reviewer_id = reviewer_id
            proposals = [proposal if p.id == proposal.id else p for p in proposals]
            payload = {'kb': kb.model_dump(), 'proposals': [p.model_dump() for p in proposals]}
            self.store.write('.approval-journal.json', payload)
            self.store.write('kb.json', payload['kb'])
            self.store.write('pending_proposals.json', payload['proposals'])
            (self.store.directory / '.approval-journal.json').unlink()
            return proposal

def approve_proposal(proposal_id, reviewer_id, edits=None):
    return Governance().approve_proposal(proposal_id, reviewer_id, edits)

def reject_proposal(proposal_id, reviewer_id):
    return Governance().reject_proposal(proposal_id, reviewer_id)
