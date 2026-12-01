from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, JsonValue

Status = Literal['verified_by_owner', 'pending_owner_approval']

class StrictModel(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)

class Evidence(StrictModel):
    source_url: str = Field(min_length=1)
    evidence_quote: str = Field(min_length=1)

class Record(StrictModel):
    id: str
    name: str
    source_url: str = Field(min_length=1)
    approval_status: Status
    evidence: dict[str, Evidence]

class Technology(Record):
    modality_category: str
    biological_applications: list[str]
    capabilities: dict[str, JsonValue]

class Node(Record):
    country: str
    facilities: list[str]
    technology_ids: list[str]
    capabilities: dict[str, JsonValue]

class AnalysisWorkflow(Record):
    supported_modalities: list[str]
    description: str

class DataService(Record):
    supported_formats: list[str]
    description: str

class SchemaFieldDefinition(StrictModel):
    field_name: str
    entity_type: Literal['Technology', 'Node']
    data_type: Literal['string', 'number', 'boolean', 'array']
    description: str
    approval_status: Status

class KnowledgeBase(StrictModel):
    demo_notice: str = ''
    technologies: list[Technology]
    nodes: list[Node]
    analysis_workflows: list[AnalysisWorkflow]
    data_services: list[DataService]
    schema_fields: list[SchemaFieldDefinition]

class ExperimentRequest(StrictModel):
    biological_goal: str
    sample_type: str
    required_constraints: dict[str, JsonValue] = Field(default_factory=dict)
    needs_image_analysis: bool = True
    needs_data_hosting: bool = True
    raw_problem_text: str | None = None

class SchemaGap(StrictModel):
    entity_type: Literal['Technology', 'Node'] = 'Node'
    entity_id: str
    field_name: str
    reason: str

class SchemaGapProposal(StrictModel):
    id: str
    gap: SchemaGap
    value: JsonValue
    evidence: Evidence
    field_definition: SchemaFieldDefinition
    approval_status: Literal['pending_owner_approval', 'verified_by_owner', 'rejected'] = 'pending_owner_approval'
    reviewer_id: str | None = None

class Recommendation(StrictModel):
    id: str
    name: str
    source_url: str
    matched_capability_evidence: dict[str, Evidence]
    connected_ids: list[str] = Field(default_factory=list)

class ProblemTranslation(StrictModel):
    biological_problem: str
    target_scale: JsonValue = None
    phototoxicity_constraint: JsonValue = None
    derived_constraints: dict[str, JsonValue] = Field(default_factory=dict)
    recommended_output_format: str | None = None
    selection_rationale: list[str] = Field(default_factory=list)
    evidence: dict[str, Evidence] = Field(default_factory=dict)
    note: str = 'Presentation summary only; no inferred capability or additional matching constraint.'

class PathwayBlueprint(StrictModel):
    sample_type_used: str
    recommended_technologies: list[Recommendation] = Field(default_factory=list)
    qualifying_nodes: list[Recommendation] = Field(default_factory=list)
    analysis_workflows: list[Recommendation] = Field(default_factory=list)
    data_services: list[Recommendation] = Field(default_factory=list)
    missing_gaps: list[SchemaGap] = Field(default_factory=list)
    pending_proposal_ids: list[str] = Field(default_factory=list)
    complete: bool = False
    problem_translation: ProblemTranslation | None = None
    access_portal_handoff: dict[str, JsonValue] | None = None
