import type { AnalysisStatus, Finding, ShownStatus } from '../types/audit'

const TONE: Record<ShownStatus, string> = {
  violation: 'border-red-300 bg-red-50 text-red-700',
  deficient: 'border-orange-300 bg-orange-50 text-orange-700',
  needs_review: 'border-amber-300 bg-amber-50 text-amber-800',
  conforming: 'border-emerald-300 bg-emerald-50 text-emerald-700',
  not_checked: 'border-dashed border-neutral-400 bg-white text-neutral-600',
  not_applicable: 'border-neutral-200 bg-neutral-50 text-neutral-500',
}
export const STATUS_LABEL: Record<ShownStatus, string> = { violation: '위반', deficient: '미흡', needs_review: '확인필요', conforming: '적합', not_checked: '점검 안 함', not_applicable: '해당없음' }
export const ANALYSIS_LABEL: Record<AnalysisStatus, string> = { queued: '대기 중', running: '분석 중', needs_review: '검수 필요', completed: '완료', failed: '실패' }

/** 화면에 보일 상태: 동의서로 판단할 것이 아닌 확인필요는 '점검 안 함' */
export const shownStatus = (finding: Finding): ShownStatus => (finding.not_checked ? 'not_checked' : finding.status)

export function StatusBadge({ status }: { status: ShownStatus }) {
  return <span className={`inline-flex shrink-0 items-center whitespace-nowrap rounded border px-2 py-0.5 text-xs font-medium ${TONE[status]}`}>{STATUS_LABEL[status]}</span>
}
