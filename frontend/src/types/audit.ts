// docs/openapi.yaml (v0.3.0) 의 스키마와 필드명을 맞춘다.
export type FindingStatus = 'violation' | 'deficient' | 'needs_review' | 'conforming' | 'not_applicable'
/** 화면·보고서에 보이는 상태(0.4.27). '점검 안 함'은 저장된 상태가 확인필요(목록 항목의 글자 크기는 적합)지만 동의서로 판단할 것이 아니라 건수에서 뺀 판정이다 */
export type ShownStatus = FindingStatus | 'not_checked'
export type NotCheckedKind = 'manual' | 'no_problem_found' | 'detail_screen' | 'outside_document' | 'not_this_consent'
export type AnalysisStatus = 'queued' | 'running' | 'needs_review' | 'completed' | 'failed'
export type SlotType = 'purpose' | 'items' | 'retention_period' | 'recipient' | 'provision_purpose' | 'refusal_right' | 'disadvantage' | 'legal_basis' | 'overseas_country' | 'overseas_method' | 'consent_scope'
export type DocumentType = 'collection_use' | 'third_party' | 'marketing' | 'sensitive' | 'child' | 'notice' | 'overseas' | 'consignment' | 'auto'
export type EmphasisFlag = 'is_bold' | 'is_larger' | 'has_underline' | 'color_highlight'

export interface Meta {
  rule_version: string
  pattern_version: string
  threshold_version: string
  mapping_version: string
  template_version: string
  catalog_status: string
  status_labels: Record<FindingStatus, string>
  status_priority: FindingStatus[]
  slot_labels: Record<SlotType, string>
  cases: { case_id: string; type: 'A' | 'B' | 'C'; title: string }[]
  isms_p_mapping: { status?: string; status_label?: string; version?: string }
}

export interface Project {
  id: string
  name: string
  service_name: string
  document_type: DocumentType
  actor_role: string
  age_group: 'adult' | 'includes_under_14' | 'unknown'
  created_at: string
}

export type CaptureState = 'unknown' | 'initial' | 'after_interaction'  // 예전 입력. 0.4.26 부터 화면에서 받지 않는다
export type ConsentControl = 'unknown' | 'present' | 'absent'
export type InitialState = 'unknown' | 'off' | 'on' | 'as_shown'

/** 사용자가 입력한 동의 수단(0.4.26). 처음 상태는 '있음'일 때만 적는다 */
export interface ConsentInput {
  consent_control: ConsentControl
  initial_state: InitialState
}

export interface Asset extends ConsentInput {
  id: string
  project_id: string
  filename: string
  sha256: string
  mime_type: string
  sort_order: number
  width: number
  height: number
  url: string
  capture_state?: CaptureState
}

export interface AnalysisPage extends ConsentInput {
  asset_id: string
  page_index: number
  width: number
  height: number
  virtual_offset: number
  overlap: number
  dark_background?: boolean
  capture_state?: CaptureState
  join?: 'separate' | 'continued'  // 앞 장과 겹치지 않은 장에만 (0.4.18)
  reading?: { lines: number; mean_confidence: number | null; dropped_lines: number; unassigned_lines: number; garbled?: boolean }  // 0.4.19 이전 분석에는 없음
}

export interface AnalysisNotice {
  code: string  // dark_mode_unsupported | page_text_garbled (0.4.19) | page_join_unconfirmed (0.4.18) | page_without_text | excluded_notice_fields | no_assessed_block | detail_not_checked (0.4.27) | ocr_model_mismatch (0.4.14)
  page_index: number | null  // null: 분석 전체 안내(ocr_model_mismatch 0.4.11, no_assessed_block 0.4.14)
  asset_id: string | null
  message: string
}

export interface Analysis {
  id: string
  project_id: string
  status: AnalysisStatus
  rule_version: string
  pattern_version: string
  threshold_version: string
  error_code: string | null
  created_at: string
  finished_at: string | null
  result_hash: string | null
  ocr_model_version: string | null
  mapping_version?: string | null
  pages: AnalysisPage[]
  notices?: AnalysisNotice[]
  /** 확인필요에는 '점검 안 함'이 들어 있지 않다 */
  finding_counts: Record<ShownStatus, number>
}

export interface VisualFeatures {
  font_height_px?: number
  font_scale_ratio?: number
  stroke_density?: number
  color_distance?: number
  has_underline?: boolean
  is_larger?: boolean
  is_bold?: boolean
  color_highlight?: boolean
  is_emphasized?: boolean
  checked?: boolean | null
  control_type?: 'checkbox' | 'round' | 'toggle' | 'check_icon' | 'glyph' | 'glyph_choice'  // check_icon: 테두리 없는 ✓ 아이콘(0.4.12, 상태 null)
  manual_case_id?: string
  detail_chevron?: boolean  // 행 오른쪽 끝의 '>' 셰브런 모양 = 상세 표시(목록 항목, 0.4.13). 참일 때만 있음
  column_cells?: (number | null)[][]  // 머리글 행 표의 머리글 아래 열의 칸들 [x1, y1, x2, y2](0.4.15). 세로선이 없는 쪽은 null
}

export interface Region {
  id: string
  asset_id: string
  consent_block_id: string | null
  page_index: number
  kind: 'text' | 'control'
  bbox: [number, number, number, number]
  text: string
  original_text: string
  confidence: number
  visual_features: VisualFeatures
  corrected: boolean
  /** 글자 상태: 신뢰도가 낮아 확인이 필요함(unsure), 사람이 맞다고 확인함(confirmed), 사람이 고침(edited), 그 밖(clear). 체크박스는 null */
  letters: 'clear' | 'unsure' | 'confirmed' | 'edited' | null
}

export interface ConsentBlock {
  id: string
  analysis_id: string
  order_index: number
  is_master: boolean
  region_ids: string[]
  document_type: string
  block_type: 'A' | 'B' | 'C' | null
  header_text: string
  checkbox_region_ids: string[]
  areas: string[]
  case_ids: string[]
  primary_case: string | null
  routing_notes: string[]
  /** 이 동의에 직접 입력한 동의 수단. null 이면 캡처 입력을 따른다 */
  consent_control: ConsentControl | null
  initial_state: InitialState | null
  /** 동의 수단을 점검하는 블록인가(안내문·이용약관·전체 동의 등은 아니다) */
  takes_consent_input: boolean
}

export interface SemanticSlot {
  id: string
  analysis_id: string
  slot_type: SlotType
  region_ids: string[]
  value: string
  source: 'automatic' | 'manual'
  consent_block_id: string | null
}

export interface Evidence {
  asset_id: string
  page_index: number
  bbox: [number, number, number, number]
  quote: string
  region_id: string | null
  kind: 'region' | 'search_area'
}

export interface Finding {
  id: string
  rule_id: string
  parent_id: string
  title: string
  rule_class: string
  legal_basis: string
  automation_level: 'manual' | 'partial' | 'dom'
  status: FindingStatus
  status_label: string
  reason: string
  reason_codes?: string[]  // 0.4.8 사유 코드(판단용). 옛 분석에는 없다
  recommendation: string
  isms_p_controls: string[]
  evidence: Evidence[]
  /** 확인필요의 원인 코드. '점검 안 함'인지 나누는 데 쓴다 */
  review_causes: string[]
  /** '점검 안 함'의 종류와 이유. 아니면 null 과 빈 글 */
  not_checked: NotCheckedKind | null
  not_checked_reason: string
  /** 남는 확인필요에서 동의서의 무엇을 볼지 */
  look_at: string[]
  audit_questions: string[]
  evidence_required: string[]
  consent_block_id: string | null
  case_id: string | null
}

export interface IsmsUncheckedItem {
  code: string
  control_id: string
  title: string
  check_item: string
  reason: string
}

export interface IsmsUnmappedRule {
  rule_id: string
  title: string
  legal_basis: string
  reason: string
}

export interface IsmsSummary {
  items: IsmsItem[]
  isms_p_unchecked?: IsmsUncheckedItem[]
  isms_p_unchecked_note?: string
  isms_p_unmapped_rules?: IsmsUnmappedRule[]
  isms_p_unmapped_note?: string
}

export interface IsmsItem {
  control_id: string
  title: string
  check_item: string
  status: ShownStatus
  finding_count: number
  rule_ids: string[]
  status_counts: Partial<Record<ShownStatus, number>>
  deciding_findings?: DecidingFinding[]
  other_rule_ids?: string[]
}

/** ISMS-P 코드의 최종 상태와 같은 상태인 판정(규칙·블록·페이지). */
export interface DecidingFinding {
  rule_id: string
  status: ShownStatus
  block_number: number | null
  block_title: string
  pages: number[]
}

export interface ReviewSummary {
  analysis_id: string
  pending: number
  reviewed: number
  pending_by_status: Record<FindingStatus, number>
  unmatched: number
  /** 새로 지적했는데 제출용 사유를 적지 않은 검수 판정 */
  reason_missing: number
}

export interface Review {
  id: string
  analysis_id: string
  rule_id: string
  consent_block_id: string | null
  expected_status: FindingStatus | null
  tool_status: FindingStatus
  current_status: FindingStatus
  agrees: boolean
  /** 짝이 되는 판정이 지금도 있는가(글자·Case 를 고치면 없어질 수 있다) */
  matched: boolean
  /** 내부 메모(제출용에 나가지 않음) */
  note: string
  /** 도구가 지적하지 않은 것을 새로 지적할 때 제출용에 싣는 사유 */
  client_reason: string
  updated_at: string
}

export interface HtmlField {
  key: string
  label: string
  emphasis: boolean
  detected_value: string
  /** 입력칸에 미리 채울 값. 위반·미흡인 판정에 쓰인 값은 비어 있다 */
  value: string
  review: { status: FindingStatus; original: string; filled: boolean; reasons: { rule_id: string | null; status: FindingStatus; reason: string }[] } | null
}

export interface HtmlFieldPlan {
  case_id: string
  consent_block_id: string | null
  template_version: string
  /** 안내문 한 장으로 합칠 수 있는 블록 */
  combinable_block_ids: string[]
  attach_night: boolean
  fields: HtmlField[]
}

/** 양호 HTML 을 만들 대상. target_case_id 는 사용자가 Case 를 직접 고른 때만 보낸다 — 고르지 않으면 서버가 안내문 제안과 야간 수신 동의 절을 정한다 */
export interface HtmlTarget {
  consent_block_id?: string
  consent_block_ids?: string[]
  target_case_id?: string
}

export interface HtmlArtifact {
  id: string
  analysis_id: string
  template_version: string
  case_id: string
  template: string
  download_url: string
  placeholders: string[]
}

export interface Page<T> {
  data: T[]
  pagination: { next_cursor: string | null; has_more: boolean }
}

/** 다시 평가해서 달라진 것: 판정이 바뀐 것(전·후)과 사유만 바뀐 건수 */
export interface CorrectionChanges {
  findings: { rule_id: string; title: string; consent_block_id: string | null; before: ShownStatus | null; after: ShownStatus | null }[]
  reason_only: number
}

export interface CorrectionPatch {
  text?: string
  is_bold?: boolean
  is_larger?: boolean
  has_underline?: boolean
  color_highlight?: boolean
  checked?: boolean | null
  case_id?: string
  consent_block_id?: string | null
  /** 읽은 글자가 맞음(true), 그 확인을 취소(false). 혼자만 보낸다 */
  text_confirmed?: boolean
}
