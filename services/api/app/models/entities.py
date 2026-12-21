from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Table,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


def new_id() -> str:
    return str(uuid.uuid4())


item_tags = Table(
    "item_tags",
    Base.metadata,
    Column("item_id", String(36), ForeignKey("items.id", ondelete="CASCADE"), primary_key=True),
    Column("tag_id", String(36), ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True),
)

collection_items = Table(
    "collection_items",
    Base.metadata,
    Column(
        "collection_id",
        String(36),
        ForeignKey("collections.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column("item_id", String(36), ForeignKey("items.id", ondelete="CASCADE"), primary_key=True),
    Column("added_at", DateTime(timezone=True), default=utcnow, nullable=False),
)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(128), default="", nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    role: Mapped[str] = mapped_column(String(16), default="member", nullable=False)  # admin | member
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_active_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Item(Base):
    __tablename__ = "items"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )

    # Layer A: Source Record
    platform: Mapped[str] = mapped_column(String(32), default="manual", index=True)
    original_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    normalized_url: Mapped[str | None] = mapped_column(Text, nullable=True, index=True)
    platform_item_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    creator_handle: Mapped[str | None] = mapped_column(String(128), nullable=True)
    original_title: Mapped[str | None] = mapped_column(Text, nullable=True)
    original_caption: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    source_availability: Mapped[str] = mapped_column(String(32), default="not_checked", index=True)
    source_availability_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    import_method: Mapped[str] = mapped_column(String(32), default="manual")

    # Preservation & Workflow State
    preservation_mode: Mapped[str] = mapped_column(String(32), default="knowledge_capsule", index=True)
    processing_status: Mapped[str] = mapped_column(String(32), default="queued", index=True)
    review_status: Mapped[str] = mapped_column(String(32), default="unreviewed", index=True)
    user_status: Mapped[str] = mapped_column(String(32), default="to_try", index=True)
    rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    personal_notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    is_pinned_offline: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    # Relationships
    assets: Mapped[list[Asset]] = relationship(
        back_populates="item", cascade="all, delete-orphan", order_by="Asset.created_at"
    )
    transcript: Mapped[Transcript | None] = relationship(
        back_populates="item", cascade="all, delete-orphan", uselist=False
    )
    knowledge: Mapped[KnowledgeCapsule | None] = relationship(
        back_populates="item", cascade="all, delete-orphan", uselist=False
    )
    tags: Mapped[list[Tag]] = relationship(secondary=item_tags, back_populates="items")
    collections: Mapped[list[Collection]] = relationship(
        secondary=collection_items, back_populates="items"
    )
    jobs: Mapped[list[ProcessingJob]] = relationship(
        back_populates="item", cascade="all, delete-orphan", order_by="ProcessingJob.created_at.desc()"
    )
    events: Mapped[list[ProcessingEvent]] = relationship(
        back_populates="item", cascade="all, delete-orphan", order_by="ProcessingEvent.created_at.desc()"
    )


class Asset(Base):
    __tablename__ = "assets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    item_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("items.id", ondelete="CASCADE"), index=True
    )
    asset_type: Mapped[str] = mapped_column(
        String(32), index=True
    )  # thumbnail | keyframe | video | audio | image | generated
    origin: Mapped[str] = mapped_column(
        String(32), default="platform"
    )  # platform | user_upload | generated | export
    relative_path: Mapped[str] = mapped_column(Text, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(128), default="application/octet-stream")
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    sha256_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    timestamp_sec: Mapped[float | None] = mapped_column(Float, nullable=True)
    caption: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    item: Mapped[Item] = relationship(back_populates="assets")


class Transcript(Base):
    __tablename__ = "transcripts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    item_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("items.id", ondelete="CASCADE"), unique=True, index=True
    )
    full_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    segments_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    language: Mapped[str] = mapped_column(String(16), default="en")
    speech_detected: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    source: Mapped[str] = mapped_column(String(32), default="stt")  # youtube_captions | stt | manual
    model_used: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    item: Mapped[Item] = relationship(back_populates="transcript")


class KnowledgeCapsule(Base):
    __tablename__ = "knowledge_capsules"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    item_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("items.id", ondelete="CASCADE"), unique=True, index=True
    )
    category: Mapped[str] = mapped_column(String(64), default="misc", index=True)
    subcategory: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    extraction_depth: Mapped[str] = mapped_column(
        String(32), default="full_capsule"
    )  # full_capsule | visual_tag_only | link_only
    title: Mapped[str] = mapped_column(Text, default="", nullable=False)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)

    # JSON arrays of ProvenanceEntry dicts: {text, provenance, evidence_ref}
    key_points_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    steps_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    caveats_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    missing_info_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    suggested_actions_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    category_fields_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    fact_checks_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)

    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    model_used: Mapped[str | None] = mapped_column(String(128), nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    user_edited: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    item: Mapped[Item] = relationship(back_populates="knowledge")


class Tag(Base):
    __tablename__ = "tags"
    __table_args__ = (UniqueConstraint("owner_id", "name", name="uq_tag_owner_name"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    items: Mapped[list[Item]] = relationship(secondary=item_tags, back_populates="tags")


class Collection(Base):
    __tablename__ = "collections"
    __table_args__ = (UniqueConstraint("owner_id", "name", name="uq_collection_owner_name"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    color: Mapped[str | None] = mapped_column(String(32), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    items: Mapped[list[Item]] = relationship(secondary=collection_items, back_populates="collections")


class ItemLink(Base):
    __tablename__ = "item_links"
    __table_args__ = (
        UniqueConstraint("source_item_id", "target_item_id", "relation_type", name="uq_item_link"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    source_item_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("items.id", ondelete="CASCADE"), index=True
    )
    target_item_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("items.id", ondelete="CASCADE"), index=True
    )
    relation_type: Mapped[str] = mapped_column(
        String(32), default="related"
    )  # related | builds_on | variation_of | duplicate_of
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ProcessingJob(Base):
    __tablename__ = "processing_jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    item_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("items.id", ondelete="CASCADE"), index=True
    )
    job_type: Mapped[str] = mapped_column(String(32), default="full_pipeline")
    status: Mapped[str] = mapped_column(
        String(32), default="queued", index=True
    )  # queued | running | completed | completed_with_warnings | failed | cancelled
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    next_retry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    item: Mapped[Item] = relationship(back_populates="jobs")


class ProcessingEvent(Base):
    __tablename__ = "processing_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    item_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("items.id", ondelete="CASCADE"), index=True
    )
    job_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    stage: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    message: Mapped[str] = mapped_column(Text, default="", nullable=False)
    metadata_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    item: Mapped[Item] = relationship(back_populates="events")


class AppSetting(Base):
    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(Text, default="", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )
