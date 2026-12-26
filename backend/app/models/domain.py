from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Project(Base):
    __tablename__ = "projects"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    service_name: Mapped[str] = mapped_column(String(200))
    document_type: Mapped[str] = mapped_column(String(32))
    actor_role: Mapped[str] = mapped_column(String(32), default="unknown")
    age_group: Mapped[str] = mapped_column(String(32), default="unknown")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Asset(Base):
    __tablename__ = "assets"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    filename: Mapped[str] = mapped_column(String(255))
    stored_name: Mapped[str] = mapped_column(String(64))
    sha256: Mapped[str] = mapped_column(String(64))
    mime_type: Mapped[str] = mapped_column(String(32))
    sort_order: Mapped[int] = mapped_column(Integer)
    width: Mapped[int] = mapped_column(Integer)
    height: Mapped[int] = mapped_column(Integer)
    # 업로드 시 검수자 표시: unknown(기본) | initial(최초 진입 화면) | after_interaction(조작 후 화면)
    capture_state: Mapped[str] = mapped_column(String(24), default="unknown", server_default="unknown")
    # 업로드 시 입력한 동의 수단(CONSENT-INPUT): 체크박스 있음·없음·모름, 처음 상태 꺼짐·켜짐·화면에 보이는 그대로·모름
    consent_control: Mapped[str] = mapped_column(String(8), default="unknown", server_default="unknown")
    initial_state: Mapped[str] = mapped_column(String(12), default="unknown", server_default="unknown")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Analysis(Base):
    __tablename__ = "analyses"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(16), default="queued")
    rule_version: Mapped[str] = mapped_column(String(16))
    pattern_version: Mapped[str] = mapped_column(String(16))
    threshold_version: Mapped[str] = mapped_column(String(16))
    stitch_images: Mapped[bool] = mapped_column(Boolean, default=True)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    result_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    ocr_model_version: Mapped[str | None] = mapped_column(String(160), nullable=True)
    mapping_version: Mapped[str | None] = mapped_column(String(16), nullable=True)  # ISMS-P 매핑 버전(결정론 버전 5종의 하나, 이전 분석은 비어 있음)
    # 기록만(result_hash 미포함, S6-02 2026-12-11 결정 ④): 엔진 소스 해시, 실제 설치 패키지 버전·모델 파일 대조. 이전 분석은 비어 있음
    engine_version: Mapped[str | None] = mapped_column(String(16), nullable=True)
    runtime_versions: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    pages: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Region(Base):
    __tablename__ = "regions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    analysis_id: Mapped[str] = mapped_column(ForeignKey("analyses.id", ondelete="CASCADE"), index=True)
    asset_id: Mapped[str] = mapped_column(String(36))
    consent_block_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    order_index: Mapped[int] = mapped_column(Integer)
    page_index: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(16))
    bbox: Mapped[list[float]] = mapped_column(JSON)
    virtual_y1: Mapped[float] = mapped_column(Float)
    virtual_y2: Mapped[float] = mapped_column(Float)
    text: Mapped[str] = mapped_column(Text)
    original_text: Mapped[str] = mapped_column(Text)
    confidence: Mapped[float] = mapped_column(Float)
    visual_features: Mapped[dict[str, Any]] = mapped_column(JSON)
    corrected: Mapped[bool] = mapped_column(Boolean, default=False)


class ConsentBlock(Base):
    __tablename__ = "consent_blocks"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    analysis_id: Mapped[str] = mapped_column(ForeignKey("analyses.id", ondelete="CASCADE"), index=True)
    order_index: Mapped[int] = mapped_column(Integer)
    header_region_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    is_master: Mapped[bool] = mapped_column(Boolean, default=False)
    data: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)  # 재평가 때마다 다시 계산되는 값(유형·영역·Case 등)
    # 이 동의에 직접 입력한 동의 수단. None 이면 캡처 입력을 따른다(CONSENT-INPUT)
    consent_control: Mapped[str | None] = mapped_column(String(8), nullable=True)
    initial_state: Mapped[str | None] = mapped_column(String(12), nullable=True)


class Slot(Base):
    __tablename__ = "slots"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    analysis_id: Mapped[str] = mapped_column(ForeignKey("analyses.id", ondelete="CASCADE"), index=True)
    consent_block_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    slot_type: Mapped[str] = mapped_column(String(32))
    value: Mapped[str] = mapped_column(Text, default="")
    region_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    source: Mapped[str] = mapped_column(String(16))
    order_index: Mapped[int] = mapped_column(Integer, default=0)


class Finding(Base):
    __tablename__ = "findings"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    analysis_id: Mapped[str] = mapped_column(ForeignKey("analyses.id", ondelete="CASCADE"), index=True)
    order_index: Mapped[int] = mapped_column(Integer)
    rule_id: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(16))
    consent_block_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    data: Mapped[dict[str, Any]] = mapped_column(JSON)


class Correction(Base):
    __tablename__ = "corrections"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    analysis_id: Mapped[str] = mapped_column(ForeignKey("analyses.id", ondelete="CASCADE"), index=True)
    region_id: Mapped[str] = mapped_column(String(36))
    consent_block_id: Mapped[str | None] = mapped_column(String(36), nullable=True)   # 동의의 입력을 바꾼 이력이면 그 블록(region_id 는 그 블록의 제목)
    patch: Mapped[dict[str, Any]] = mapped_column(JSON)
    previous: Mapped[dict[str, Any]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Review(Base):
    """검수자 판정. 규칙 재평가로 finding 이 다시 만들어져도 유지되도록 (규칙, 블록)으로 묶는다."""
    __tablename__ = "reviews"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    analysis_id: Mapped[str] = mapped_column(ForeignKey("analyses.id", ondelete="CASCADE"), index=True)
    rule_id: Mapped[str] = mapped_column(String(32))
    consent_block_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    expected_status: Mapped[str | None] = mapped_column(String(16), nullable=True)  # None = 도구 판정에 동의
    tool_status: Mapped[str] = mapped_column(String(16))
    note: Mapped[str] = mapped_column(Text, default="")   # 내부 메모. 제출용에 쓰지 않는다
    client_reason: Mapped[str] = mapped_column(Text, default="", server_default="")   # 검수자가 새로 지적한 행의 제출용 사유(CLIENT-REASON)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class HtmlArtifact(Base):
    __tablename__ = "html_artifacts"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    analysis_id: Mapped[str] = mapped_column(ForeignKey("analyses.id", ondelete="CASCADE"), index=True)
    template_version: Mapped[str] = mapped_column(String(32))
    case_id: Mapped[str] = mapped_column(String(16))
    placeholders: Mapped[list[str]] = mapped_column(JSON, default=list)
    stored_name: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class FileToDelete(Base):
    """지울 파일의 기록. 프로젝트의 DB 행을 지우는 저장에 함께 적고, 파일을 지우면 뺀다. 남은 기록의 파일은 다음에 시작할 때 다시 지운다."""
    __tablename__ = "files_to_delete"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    folder: Mapped[str] = mapped_column(String(16))  # uploads | generated
    stored_name: Mapped[str] = mapped_column(String(64))  # 서버가 정한 이름(원본 파일명이 아님)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
