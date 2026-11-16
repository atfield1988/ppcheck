import type { AnalysisStatus, FindingStatus } from '../types/audit'

const TONE: Record<FindingStatus, string> = {
  violation: 'border-red-300 bg-red-50 text-red-700',
  deficient: 'border-orange-300 bg-orange-50 text-orange-700',
  needs_review: 'border-amber-300 bg-amber-50 text-amber-800',
  conforming: 'border-emerald-300 bg-emerald-50 text-emerald-700',
  not_applicable: 'border-neutral-200 bg-neutral-50 text-neutral-500',
}
export const STATUS_LABEL: Record<FindingStatus, string> = { violation: '위반', deficient: '미흡', needs_review: '확인필요', conforming: '적합', not_applicable: '해당없음' }
export const ANALYSIS_LABEL: Record<AnalysisStatus, string> = { queued: '대기 중', running: '분석 중', needs_review: '검수 필요', completed: '완료', failed: '실패' }

export function StatusBadge({ status }: { status: FindingStatus }) {
  return <span className={`inline-flex shrink-0 items-center rounded border px-2 py-0.5 text-xs font-medium ${TONE[status]}`}>{STATUS_LABEL[status]}</span>
}
