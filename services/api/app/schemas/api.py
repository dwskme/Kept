from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

ProvenanceType = Literal[
    "source_claim",
    "extracted_fact",
    "model_interpretation",
    "personal_note",
    "suggested_action",
]

PreservationMode = Literal[
    "link_only",
    "visual_snapshot",
    "knowledge_capsule",
    "offline_archive",
]

ExtractionDepth = Literal["full_capsule", "visual_tag_only", "link_only"]


class ProvenanceEntry(BaseModel):
    text: str
    provenance: ProvenanceType = "extracted_fact"
    evidence_ref: str | None = None


class AssetOut(BaseModel):
    id: str
    asset_type: str
    origin: str
    relative_path: str
    mime_type: str
    file_size_bytes: int
    sha256_hash: str | None = None
    timestamp_sec: float | None = None
    caption: str | None = None
    url: str
    created_at: datetime


class TranscriptSegment(BaseModel):
    start: float
    end: float
    text: str


class TranscriptOut(BaseModel):
    id: str
    full_text: str
    segments: list[TranscriptSegment] = Field(default_factory=list)
    language: str = "en"
    speech_detected: bool = True
    source: str
    model_used: str | None = None
    updated_at: datetime


class FactCheckSource(BaseModel):
    title: str
    url: str
    domain: str
    source_type: Literal["web", "wikipedia", "pubmed", "crossref"] = "web"
    snippet: str = ""


class FactCheckClaim(BaseModel):
    id: str
    claim: str
    verdict: Literal["supported", "disputed", "contradicted", "insufficient_evidence"] = (
        "insufficient_evidence"
    )
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    explanation: str = ""
    sources: list[FactCheckSource] = Field(default_factory=list)
    checked_at: str = ""


class FactCheckReport(BaseModel):
    status: Literal["idle", "running", "completed", "no_claims", "ai_offline", "error"] = "idle"
    stage: str = ""
    completed_claims: int = 0
    total_claims: int = 0
    started_at: str | None = None
    summary_counts: dict[str, int] = Field(default_factory=dict)
    claims: list[FactCheckClaim] = Field(default_factory=list)
    checked_at: str | None = None
    model_used: str | None = None
    note: str = ""


class ActiveFactCheckOut(BaseModel):
    item_id: str
    title: str
    status: str
    stage: str = ""
    completed_claims: int = 0
    total_claims: int = 0
    started_at: str | None = None


class KnowledgeCapsuleOut(BaseModel):
    id: str
    category: str
    subcategory: str | None = None
    extraction_depth: str = "full_capsule"
    title: str
    summary: str
    key_points: list[ProvenanceEntry] = Field(default_factory=list)
    steps: list[ProvenanceEntry] = Field(default_factory=list)
    caveats: list[ProvenanceEntry] = Field(default_factory=list)
    missing_info: list[ProvenanceEntry] = Field(default_factory=list)
    suggested_actions: list[ProvenanceEntry] = Field(default_factory=list)
    category_fields: dict[str, Any] = Field(default_factory=dict)
    fact_check: FactCheckReport | None = None
    confidence: float | None = None
    model_used: str | None = None
    version: int = 1
    user_edited: bool = False
    updated_at: datetime


class ProcessingJobOut(BaseModel):
    id: str
    item_id: str
    job_type: str
    status: str
    attempts: int
    max_attempts: int
    error_code: str | None = None
    error_message: str | None = None
    next_retry_at: datetime | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    created_at: datetime


class ProcessingEventOut(BaseModel):
    id: str
    stage: str
    status: str
    message: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class ItemLinkOut(BaseModel):
    id: str
    source_item_id: str
    target_item_id: str
    relation_type: str
    note: str | None = None
    target_title: str | None = None
    created_at: datetime


class ItemSummaryOut(BaseModel):
    id: str
    platform: str
    original_url: str | None = None
    creator_handle: str | None = None
    title: str
    summary: str = ""
    category: str = "misc"
    subcategory: str | None = None
    extraction_depth: str = "full_capsule"
    source_availability: str
    preservation_mode: str
    processing_status: str
    processing_stage: str | None = None
    processing_progress: int = 100
    review_status: str
    user_status: str
    rating: int | None = None
    is_pinned_offline: bool = False
    thumbnail_url: str | None = None
    tags: list[str] = Field(default_factory=list)
    collection_ids: list[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class ItemDetailOut(ItemSummaryOut):
    normalized_url: str | None = None
    platform_item_id: str | None = None
    original_title: str | None = None
    original_caption: str | None = None
    source_availability_reason: str | None = None
    source_last_checked_at: datetime | None = None
    import_method: str
    personal_notes: str = ""
    assets: list[AssetOut] = Field(default_factory=list)
    transcript: TranscriptOut | None = None
    knowledge: KnowledgeCapsuleOut | None = None
    links: list[ItemLinkOut] = Field(default_factory=list)
    jobs: list[ProcessingJobOut] = Field(default_factory=list)
    events: list[ProcessingEventOut] = Field(default_factory=list)


class CaptureItemIn(BaseModel):
    url: str | None = None
    title: str | None = None
    caption: str | None = None
    personal_notes: str = ""
    category: str | None = None
    subcategory: str | None = None
    tags: list[str] = Field(default_factory=list)
    collection_ids: list[str] = Field(default_factory=list)
    preservation_mode: PreservationMode = "knowledge_capsule"
    import_method: str = "manual"
    enqueue_processing: bool = True


class CaptureItemResult(BaseModel):
    item: ItemDetailOut
    duplicate_of_id: str | None = None
    already_exists: bool = False
    enqueued_job_id: str | None = None


class SuggestRequest(BaseModel):
    url: str | None = None
    title: str | None = None
    caption: str | None = None
    notes: str | None = None


class SuggestResponse(BaseModel):
    suggested_category: str
    suggested_subcategory: str | None = None
    suggested_tags: list[str] = Field(default_factory=list)
    existing_categories: list[str] = Field(default_factory=list)
    existing_tags: list[str] = Field(default_factory=list)


class KnowledgeUpdateIn(BaseModel):
    category: str | None = None
    subcategory: str | None = None
    extraction_depth: ExtractionDepth | None = None
    title: str | None = None
    summary: str | None = None
    key_points: list[ProvenanceEntry] | None = None
    steps: list[ProvenanceEntry] | None = None
    caveats: list[ProvenanceEntry] | None = None
    missing_info: list[ProvenanceEntry] | None = None
    suggested_actions: list[ProvenanceEntry] | None = None
    category_fields: dict[str, Any] | None = None


class ItemUpdateIn(BaseModel):
    original_title: str | None = None
    original_caption: str | None = None
    creator_handle: str | None = None
    source_availability: str | None = None
    source_availability_reason: str | None = None
    preservation_mode: PreservationMode | None = None
    review_status: str | None = None
    user_status: str | None = None
    rating: int | None = Field(default=None, ge=1, le=5)
    personal_notes: str | None = None
    is_pinned_offline: bool | None = None
    tags: list[str] | None = None
    collection_ids: list[str] | None = None
    knowledge: KnowledgeUpdateIn | None = None


class TranscriptManualIn(BaseModel):
    full_text: str
    language: str = "en"
    speech_detected: bool = True


class CollectionCreateIn(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    description: str = ""
    color: str | None = None


class CollectionUpdateIn(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    description: str | None = None
    color: str | None = None


class CollectionOut(BaseModel):
    id: str
    name: str
    description: str
    color: str | None = None
    item_count: int = 0
    preview_thumbnails: list[str] = Field(default_factory=list)
    created_at: datetime


class ItemLinkCreateIn(BaseModel):
    source_item_id: str
    target_item_id: str
    relation_type: Literal["related", "builds_on", "variation_of", "duplicate_of"] = "related"
    note: str | None = None


class GraphNode(BaseModel):
    id: str
    label: str
    node_type: Literal["item", "category", "subcategory", "tag"]
    category: str | None = None
    item_id: str | None = None
    count: int = 1


class GraphEdge(BaseModel):
    source: str
    target: str
    edge_type: str


class GraphResponse(BaseModel):
    nodes: list[GraphNode]
    edges: list[GraphEdge]
