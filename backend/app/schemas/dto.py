"""요청 본문 스키마(docs/openapi.yaml 기준)."""
from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

SlotType = Literal["purpose", "items", "retention_period", "recipient", "provision_purpose", "refusal_right", "disadvantage", "legal_basis", "overseas_country", "overseas_method", "consent_scope"]
FindingStatus = Literal["violation", "deficient", "needs_review", "conforming", "not_applicable"]
CaptureState = Literal["unknown", "initial", "after_interaction"]  # rule_engine.CAPTURE_STATES 와 같아야 한다(테스트가 대조). 예전 입력(0.4.26 부터 화면에서 받지 않는다)
ConsentControl = Literal["unknown", "present", "absent"]  # 동의 체크박스 있음·없음·모름(rule_engine.CONSENT_CONTROLS)
InitialState = Literal["unknown", "off", "on", "as_shown"]  # 처음 상태: 꺼짐·켜짐·화면에 보이는 그대로·모름(rule_engine.INITIAL_STATES)


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ProjectCreate(Strict):
    name: str = Field(min_length=1, max_length=200)
    service_name: str = Field(max_length=200)
    document_type: Literal["collection_use", "third_party", "marketing", "sensitive", "child", "notice", "overseas", "consignment", "auto"]
    actor_role: Literal["controller", "processor", "third_party", "unknown"] = "unknown"
    age_group: Literal["adult", "includes_under_14", "unknown"] = "unknown"


class AnalysisCreate(Strict):
    rule_version: str
    pattern_version: str
    threshold_version: str
    mapping_version: str | None = None  # 주면 서버 값과 같아야 한다. 분석에는 항상 서버의 매핑 버전을 기록한다(0.4.6)
    stitch_images: bool = True


def state_needs_a_checkbox(control: str | None, state: str) -> None:
    """처음 상태는 동의 체크박스가 '있음'일 때만 적는다."""
    if state != "unknown" and control != "present":
        raise ValueError("initial_state 는 consent_control 이 present 일 때만 적습니다.")


class ConsentInputSave(Strict):
    """동의 하나에 입력한 동의 수단(0.4.26). consent_control 이 null 이면 캡처 입력을 다시 따른다."""
    consent_control: ConsentControl | None
    initial_state: InitialState = "unknown"

    @model_validator(mode="after")
    def state_fits(self) -> "ConsentInputSave":
        state_needs_a_checkbox(self.consent_control, self.initial_state)
        return self


class CorrectionPatch(Strict):
    text: str | None = None
    is_bold: bool | None = None
    is_larger: bool | None = None
    has_underline: bool | None = None
    color_highlight: bool | None = None
    checked: bool | None = None
    case_id: str | None = None
    consent_block_id: UUID | None = None
    text_confirmed: bool | None = None   # 읽은 글자가 맞음(true)·그 확인을 취소(false). 글자는 바꾸지 않는다(0.4.25)

    @model_validator(mode="after")
    def confirming_stands_alone(self) -> "CorrectionPatch":
        """맞다고 확인하면서 다른 것을 함께 고치면 무엇을 확인했는지 알 수 없다."""
        if "text_confirmed" in self.model_fields_set and (self.text_confirmed is None or len(self.model_fields_set) > 1):
            raise ValueError("text_confirmed 는 true 나 false 로 혼자만 보냅니다.")
        return self


class CorrectionCreate(Strict):
    region_id: UUID
    patch: CorrectionPatch
    rerun_rules: bool = True


class SlotCreate(Strict):
    slot_type: SlotType
    region_ids: list[UUID] = Field(min_length=1)
    value: str | None = None
    source: Literal["automatic", "manual"] = "manual"
    consent_block_id: UUID | None = None
    rerun_rules: bool = True


class ReviewSave(Strict):
    rule_id: str = Field(min_length=1, max_length=32)
    consent_block_id: UUID | None = None
    expected_status: FindingStatus | None = None  # 비우면 도구 판정에 동의
    note: str = Field(default="", max_length=2000)
    client_reason: str = Field(default="", max_length=2000)   # 제출용 사유: 도구가 지적하지 않은 것을 지적으로 바꿀 때만 쓴다(0.4.24)


class HtmlCreate(Strict):
    template_version: str
    fields: dict[str, str]
    consent_block_id: UUID | None = None
    # 같은 동의 문서의 안내문(A형)·안내문 전환 대상 블록들을 양호 HTML 하나로 합친다(0.4.9, 실사용 점검 의견 8). 주면 consent_block_id 보다 우선.
    consent_block_ids: list[UUID] | None = None
    target_case_id: str | None = None
