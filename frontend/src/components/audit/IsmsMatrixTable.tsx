import { useMemo, useState } from 'react'
import { ClipboardList, FileDown, Table2 } from 'lucide-react'
import { api } from '../../api/client'
import { useAuditStore } from '../../store/useAuditStore'
import type { Finding, FindingStatus, Review } from '../../types/audit'
import { STATUS_LABEL, StatusBadge, shownStatus } from '../StatusBadge'

// 인증심사원 검토 완료 값은 없으므로 허용된 세 상태(초안·사용자 검토 중·사용자 검토 완료) 모두 '인증심사원 검토 전'이다.
const AWAITING_AUDITOR = ['draft_needs_auditor_review', 'user_review_in_progress', 'user_reviewed_pending_auditor']
const isAwaitingAuditor = (status: string | undefined) => status !== undefined && AWAITING_AUDITOR.includes(status)

const FILTERS: (FindingStatus | 'all')[] = ['all', 'violation', 'deficient', 'needs_review', 'conforming', 'not_applicable']

const ISSUES: FindingStatus[] = ['violation', 'deficient', 'needs_review']

const VERDICTS: FindingStatus[] = ['violation', 'deficient', 'needs_review', 'conforming', 'not_applicable']

function ReviewControl({ finding, review }: { finding: Finding; review: Review | undefined }) {
  const { saveReview, removeReview, busy } = useAuditStore()
  const [open, setOpen] = useState(false)
  const [choice, setChoice] = useState<string>(review ? review.expected_status ?? 'agree' : 'agree')
  const [note, setNote] = useState(review?.note ?? '')
  const [clientReason, setClientReason] = useState(review?.client_reason ?? '')
  // 도구가 지적하지 않은 것을 새로 지적하면 제출용에 쓸 도구의 사유가 없다(IA-66)
  const added = (finding.not_checked !== null || !ISSUES.includes(finding.status)) && ISSUES.includes(choice as FindingStatus)
  if (!open) {
    return (
      <div className="mt-2 flex flex-wrap items-center gap-2 text-xs">
        {review ? (
          <span className={`chip ${review.agrees ? 'border-emerald-300 bg-emerald-50 text-emerald-800' : 'border-red-300 bg-red-50 text-red-800'}`}>
            검수: {review.expected_status ? STATUS_LABEL[review.expected_status] : '도구 판정에 동의'}{review.agrees ? '' : ` · 현재 도구 판정(${STATUS_LABEL[shownStatus(finding)]})과 다름`}{review.note ? ` · 내부 메모: ${review.note}` : ''}{review.client_reason ? ` · 제출용 사유: ${review.client_reason}` : ''}
          </span>
        ) : <span className="text-neutral-500">검수 판정 없음</span>}
        <button className="text-accent underline" onClick={() => setOpen(true)}>{review ? '판정 수정' : '검수 판정 기록'}</button>
        {review && <button className="text-neutral-500 underline" disabled={busy !== null} onClick={() => void removeReview(review)}>삭제</button>}
      </div>
    )
  }
  return (
    <form className="mt-2 flex flex-wrap items-center gap-2 rounded-md border border-line bg-paper p-2 text-xs" onSubmit={(event) => { event.preventDefault(); void saveReview(finding, choice === 'agree' ? null : (choice as FindingStatus), note, added ? clientReason : '').then(() => setOpen(false)) }}>
      <select className="field max-w-[180px]" value={choice} onChange={(event) => setChoice(event.target.value)} aria-label="검수 판정">
        <option value="agree">도구 판정에 동의({STATUS_LABEL[shownStatus(finding)]})</option>
        {VERDICTS.filter((status) => status !== finding.status).map((status) => <option key={status} value={status}>{STATUS_LABEL[status]}(으)로 정정</option>)}
      </select>
      <input className="field min-w-[220px] flex-1" placeholder="내부 메모: 판단 근거(규칙 보정에 쓰이고 제출용에는 나가지 않습니다)" value={note} maxLength={2000} onChange={(event) => setNote(event.target.value)} />
      {added && <textarea className="field w-full" rows={2} aria-label="제출용 사유" placeholder="제출용 사유: 고객에게 전달하는 보고서에 그대로 나갑니다. 비워 두면 판정만 나갑니다" value={clientReason} maxLength={2000} onChange={(event) => setClientReason(event.target.value)} />}
      <button className="btn-primary" disabled={busy !== null}>저장</button>
      <button type="button" className="btn" onClick={() => setOpen(false)}>취소</button>
    </form>
  )
}

// 블록에 붙은 해당없음(안내문 전환 대상이라 건너뛴 점검 등)은 사유가 있어 '해당없음 숨기기'에서도 보이고 검수 판정을 기록할 수 있다.
const explainedNotApplicable = (finding: Finding) => finding.status === 'not_applicable' && finding.consent_block_id !== null && finding.reason !== ''

function FindingCard({ finding, blockLabel, review }: { finding: Finding; blockLabel: string | null; review: Review | undefined }) {
  const showEvidence = useAuditStore((state) => state.showEvidence)
  return (
    <li className="px-4 py-3">
      <div className="flex flex-wrap items-center gap-2">
        <StatusBadge status={shownStatus(finding)} />
        <span className="font-mono text-xs">{finding.rule_id}</span>
        <strong>{finding.title}</strong>
        {blockLabel && <span className="chip">{blockLabel}</span>}
        <span className="chip text-neutral-500">{finding.automation_level === 'manual' ? '수동 확인 규칙' : '자동 점검'}</span>
        {finding.evidence.length > 0 && <button className="ml-auto text-xs text-accent underline" onClick={() => showEvidence(finding.evidence)}>좌표 근거 보기</button>}
      </div>
      <p className="mt-1.5">{finding.not_checked ? finding.not_checked_reason : finding.reason}</p>
      {finding.look_at.length > 0 && <p className="mt-1 text-xs text-neutral-700"><b>동의서에서 확인할 내용</b> {finding.look_at.join(' / ')}</p>}
      {finding.not_checked && finding.audit_questions.length > 0 && <p className="mt-1 text-xs text-neutral-600"><b>실제 운영에서 확인할 내용</b> {finding.audit_questions.join(' / ')}</p>}
      {finding.not_checked && finding.evidence_required.length > 0 && <p className="mt-1 text-xs text-neutral-600"><b>요청 증빙</b> {finding.evidence_required.join(' / ')}</p>}
      {finding.evidence.length > 0 && <ul className="mt-1 space-y-0.5 text-xs text-neutral-600">{finding.evidence.slice(0, 5).map((item, index) => <li key={item.region_id ?? `area-${index}`}>{item.page_index + 1}장 [{item.bbox.map((value) => Math.round(value)).join(', ')}] {item.kind === 'search_area' ? '탐색 범위(이 안에서 찾지 못함)' : `“${item.quote || '체크박스'}”`}</li>)}</ul>}
      {finding.recommendation && !finding.not_checked && <p className="mt-1 text-xs text-neutral-600"><b>충족 조건</b> {finding.recommendation}</p>}
      <p className="mt-1 text-xs text-neutral-500">근거: {finding.legal_basis} · ISMS-P {finding.isms_p_controls.join(', ')}</p>
      {(finding.status !== 'not_applicable' || explainedNotApplicable(finding)) && <ReviewControl key={review?.id ?? 'new'} finding={finding} review={review} />}
    </li>
  )
}

export function IsmsMatrixTable() {
  const { summary, unchecked, uncheckedNote, unmapped, unmappedNote, findings, blocks, meta, analysis, reviews, busy, removeReview, downloadClientReport } = useAuditStore()
  const reviewOf = (finding: Finding) => reviews.find((review) => review.rule_id === finding.rule_id && review.consent_block_id === finding.consent_block_id)
  const disagreements = reviews.filter((review) => review.matched && !review.agrees).length
  const unmatched = reviews.filter((review) => !review.matched)  // 글자·Case 를 고쳐 짝이 되는 판정이 없어진 검수 기록(IA-62)
  const [view, setView] = useState<'matrix' | 'interview'>('matrix')
  const [status, setStatus] = useState<FindingStatus | 'all'>('all')
  const [control, setControl] = useState<string | null>(null)
  const [query, setQuery] = useState('')
  const [hideEmpty, setHideEmpty] = useState(true)

  const blockLabel = (blockId: string | null) => { const block = blocks.find((item) => item.id === blockId); return block ? `블록 ${block.order_index + 1}` : null }
  const [withNotChecked, setWithNotChecked] = useState(false)  // 보고서에 '점검 안 함' 부록을 붙일지
  const matches = (finding: Finding) => (!control || finding.isms_p_controls.includes(control)) && (!query.trim() || `${finding.rule_id} ${finding.title} ${finding.reason}`.toLowerCase().includes(query.trim().toLowerCase()))
  const judged = useMemo(() => findings.filter((finding) => finding.not_checked === null), [findings])
  const leftOut = findings.filter((finding) => finding.not_checked !== null)
  const leftOutShown = leftOut.filter(matches)
  const filtered = useMemo(() => judged.filter((finding) => (status === 'all' ? finding.status !== 'not_applicable' || explainedNotApplicable(finding) || !hideEmpty : finding.status === status) && matches(finding)), [judged, status, control, query, hideEmpty])
  const rows = hideEmpty ? summary.filter((item) => item.status !== 'not_applicable') : summary
  const interview = judged.filter((finding) => finding.status === 'needs_review' || finding.status === 'violation' || finding.status === 'deficient')

  const notices = analysis?.notices ?? []
  const unassessed = notices.some((notice) => notice.code === 'no_assessed_block')  // 평가한 블록 0개: 빈 목록이 '이상 없음'으로 읽히지 않게 한다

  if (findings.length === 0) return <div className="panel p-8 text-center text-neutral-500">분석 결과가 없습니다.</div>

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <button className={view === 'matrix' ? 'btn-primary' : 'btn'} onClick={() => setView('matrix')}><Table2 size={15} />ISMS-P 집계와 규칙별 판정</button>
        <button className={view === 'interview' ? 'btn-primary' : 'btn'} onClick={() => setView('interview')}><ClipboardList size={15} />확인할 내용 ({interview.length})</button>
        {analysis && <a className="btn" href={api.reportUrl(analysis.id, 'html', 'internal', withNotChecked)} download={`audit_report_${analysis.id.slice(0, 8)}.html`}><FileDown size={15} />내부 검토용 보고서(HTML)</a>}
        {analysis && <a className="btn" href={api.reportUrl(analysis.id, 'csv', 'internal', withNotChecked)} download={`audit_report_${analysis.id.slice(0, 8)}.csv`}><FileDown size={15} />내부 검토용 판정표(CSV)</a>}
        {analysis && <button className="btn" disabled={busy !== null} onClick={() => void downloadClientReport('html', withNotChecked)} title="고객에게 전달하는 보고서. 검수 전 판정이 남아 있으면 건수를 먼저 알립니다"><FileDown size={15} />제출용 보고서(HTML)</button>}
        {analysis && <button className="btn" disabled={busy !== null} onClick={() => void downloadClientReport('csv', withNotChecked)}><FileDown size={15} />제출용 판정표(CSV)</button>}
        {analysis && reviews.length > 0 && <a className="btn" href={api.reviewExportUrl(analysis.id)} download={`review_${analysis.id.slice(0, 8)}.csv`} title="scripts/import_review_sheet.py 로 회귀 테스트에 넣는 형식"><FileDown size={15} />검수 판정 {reviews.length}건 내보내기{disagreements ? ` (불일치 ${disagreements})` : ''}</a>}
        {analysis && leftOut.length > 0 && <label className="flex items-center gap-1.5 text-xs"><input type="checkbox" checked={withNotChecked} onChange={(event) => setWithNotChecked(event.target.checked)} />보고서에 '점검 안 함' 목록을 부록으로 붙이기</label>}
        <label className="ml-auto flex items-center gap-1.5 text-xs"><input type="checkbox" checked={hideEmpty} onChange={(event) => setHideEmpty(event.target.checked)} />해당없음 숨기기</label>
        {view === 'interview' && <button className="btn" onClick={() => window.print()}>인쇄</button>}
      </div>
      {notices.map((notice) => <p key={`${notice.code}-${notice.page_index}`} className="rounded border border-amber-300 bg-amber-50 px-3 py-2 text-sm text-amber-900" data-testid="analysis-notice">{notice.page_index === null ? '' : `${notice.page_index + 1}장: `}{notice.message}</p>)}
      {meta && isAwaitingAuditor(meta.isms_p_mapping.status) && <p className="rounded border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">규칙과 ISMS-P 세부점검항목의 연결은 {meta.isms_p_mapping.status_label || '인증심사원 검토 전'}입니다. 매핑 {meta.isms_p_mapping.version} / {meta.isms_p_mapping.status} · 카탈로그 상태: {meta.catalog_status}</p>}
      {meta && !isAwaitingAuditor(meta.isms_p_mapping.status) && meta.isms_p_mapping.version && <p className="text-xs text-neutral-500">ISMS-P 매핑 {meta.isms_p_mapping.version} / {meta.isms_p_mapping.status_label || meta.isms_p_mapping.status}</p>}

      {unmatched.length > 0 && (
        <section className="rounded border border-amber-300 bg-amber-50 px-3 py-2 text-sm text-amber-900" data-testid="unmatched-reviews">
          <strong>짝이 되는 판정이 없는 검수 판정 {unmatched.length}건</strong>
          <p className="text-xs">글자나 Case를 고친 뒤 그 규칙이 더 적용되지 않아 짝이 되는 판정이 없어진 기록입니다. 제출용에는 들어가지 않습니다. 필요한 지적이면 지금 판정에 다시 기록하세요.</p>
          <ul className="mt-1 divide-y divide-amber-200 text-xs">
            {unmatched.map((review) => (
              <li key={review.id} className="flex flex-wrap items-center gap-2 py-1">
                <span className="font-mono">{review.rule_id}</span>
                {blockLabel(review.consent_block_id) && <span className="chip">{blockLabel(review.consent_block_id)}</span>}
                <span>검수: {review.expected_status ? STATUS_LABEL[review.expected_status] : `도구 판정(${STATUS_LABEL[review.tool_status]})에 동의`}{review.note ? ` · ${review.note}` : ''}</span>
                <button className="ml-auto underline" disabled={busy !== null} onClick={() => void removeReview(review)}>기록 삭제</button>
              </li>
            ))}
          </ul>
        </section>
      )}

      {view === 'matrix' ? (
        <div className="grid gap-4 xl:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
          <section className="panel overflow-hidden">
            <div className="panel-head"><div><p className="kicker">ISMS-P roll-up · 위반 &gt; 미흡 &gt; 확인필요 &gt; 적합 &gt; 점검 안 함 · 도구 판정 기준</p><h3 className="font-semibold">세부점검항목별 상태</h3></div>{control && <button className="btn" onClick={() => setControl(null)}>필터 해제</button>}</div>
            <div className="max-h-[70vh] overflow-auto">
              <table className="w-full border-collapse text-left">
                <thead className="sticky top-0 bg-paper text-xs text-neutral-600"><tr><th className="px-3 py-2">항목</th><th className="px-3 py-2">주요 확인사항</th><th className="px-3 py-2">상태</th><th className="px-3 py-2">상태를 결정한 판정</th></tr></thead>
                <tbody>
                  {rows.length === 0 && <tr><td colSpan={4} className="p-6 text-center text-neutral-500">{unassessed ? '점검한 동의가 없어 항목 상태를 정하지 못했습니다.' : '표시할 항목이 없습니다.'}</td></tr>}
                  {rows.map((item) => (
                    <tr key={item.control_id} className={`cursor-pointer border-t border-line align-top ${control === item.control_id ? 'bg-blue-50' : 'hover:bg-neutral-50'}`} onClick={() => setControl(control === item.control_id ? null : item.control_id)}>
                      <td className="whitespace-nowrap px-3 py-2 font-mono text-xs">{item.control_id}</td>
                      <td className="px-3 py-2"><strong className="block text-xs">{item.title}</strong><span className="text-xs text-neutral-600">{item.check_item}</span></td>
                      <td className="px-3 py-2"><StatusBadge status={item.status} />{item.status === 'conforming' && ((item.status_counts.not_checked ?? 0) > 0 || (item.status_counts.not_applicable ?? 0) > 0) && <span className="mt-1 block text-[11px] text-neutral-500">화면으로 확인한 범위에서 적합</span>}</td>
                      <td className="px-3 py-2 text-xs text-neutral-700" title={`관련 규칙: ${item.rule_ids.join(', ')}`}>
                        {item.status === 'conforming' && <span className="text-neutral-500">적합 판정만 있음: </span>}
                        {(item.deciding_findings ?? []).map((decided) => <span key={`${decided.rule_id}-${decided.block_number ?? 'none'}`} className="block"><span className="font-mono">{decided.rule_id}</span> ({decided.block_number ? `블록 ${decided.block_number}${decided.block_title ? ` ${decided.block_title}` : ''}` : '블록 없음'}{decided.pages.length > 0 ? `, ${decided.pages.join('·')}장` : ''})</span>)}
                        {(item.other_rule_ids ?? []).length > 0 && <span className="block text-neutral-400">그 밖: {(item.other_rule_ids ?? []).join(', ')}</span>}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <details className="border-t border-line" data-testid="isms-unchecked">
              <summary className="cursor-pointer px-4 py-2 text-xs font-semibold">도구가 점검하지 않는 확인사항 ({unchecked.length}건) — 표에 없는 코드는 적합이 아닙니다</summary>
              <p className="px-4 pb-2 text-xs text-neutral-600">{uncheckedNote}</p>
              <ul className="max-h-[40vh] divide-y divide-line overflow-auto text-xs">
                {unchecked.map((item) => (
                  <li key={item.code} className="px-4 py-2">
                    <span className="font-mono">{item.code}</span> <strong>{item.title}</strong>
                    <span className="block text-neutral-600">{item.check_item}</span>
                    <span className="block text-neutral-500">사유: {item.reason}</span>
                  </li>
                ))}
              </ul>
            </details>
            <details className="border-t border-line" data-testid="isms-unmapped">
              <summary className="cursor-pointer px-4 py-2 text-xs font-semibold">ISMS-P 대응 항목 없음(법령 점검만) ({unmapped.length}건)</summary>
              <p className="px-4 pb-2 text-xs text-neutral-600">{unmappedNote}</p>
              <ul className="max-h-[40vh] divide-y divide-line overflow-auto text-xs">
                {unmapped.map((item) => (
                  <li key={item.rule_id} className="px-4 py-2">
                    <span className="font-mono">{item.rule_id}</span> <strong>{item.title}</strong>
                    <span className="block text-neutral-600">{item.legal_basis}</span>
                    <span className="block text-neutral-500">사유: {item.reason}</span>
                  </li>
                ))}
              </ul>
            </details>
          </section>
          <section className="panel overflow-hidden">
            <div className="panel-head">
              <div><p className="kicker">Findings · {filtered.length} · 개수는 도구 판정 기준(검수 판정은 반영하지 않음)</p><h3 className="font-semibold">규칙별 판정{control ? ` — ${control}` : ''}</h3></div>
              <input className="field max-w-[200px]" placeholder="규칙 ID·제목 검색" value={query} onChange={(event) => setQuery(event.target.value)} />
            </div>
            <div className="flex flex-wrap gap-1 border-b border-line px-4 py-2">
              {FILTERS.map((item) => <button key={item} className={`rounded border px-2 py-0.5 text-xs ${status === item ? 'border-ink bg-ink text-white' : 'border-line'}`} onClick={() => setStatus(item)}>{item === 'all' ? '전체' : STATUS_LABEL[item]} {item === 'all' ? '' : judged.filter((finding) => finding.status === item).length}</button>)}
            </div>
            <ul className="max-h-[64vh] divide-y divide-line overflow-auto">
              {filtered.length === 0 && <li className="p-6 text-center text-neutral-500">{unassessed ? '점검한 동의가 없어 판정이 없습니다. 적합하다는 뜻이 아닙니다.' : '조건에 맞는 판정이 없습니다.'}</li>}
              {filtered.map((finding) => <FindingCard key={finding.id} finding={finding} blockLabel={blockLabel(finding.consent_block_id)} review={reviewOf(finding)} />)}
            </ul>
            {leftOut.length > 0 && (
              <details className="border-t border-line" data-testid="not-checked">
                <summary className="cursor-pointer px-4 py-2 text-xs font-semibold">점검 안 함 ({leftOutShown.length === leftOut.length ? '' : `${leftOutShown.length} / `}{leftOut.length}건) — 판정 건수에 넣지 않았고, 적합하다는 뜻이 아닙니다</summary>
                <ul className="max-h-[64vh] divide-y divide-line overflow-auto border-t border-line">
                  {leftOutShown.length === 0 && <li className="p-4 text-center text-neutral-500">조건에 맞는 항목이 없습니다.</li>}
                  {leftOutShown.map((finding) => <FindingCard key={finding.id} finding={finding} blockLabel={blockLabel(finding.consent_block_id)} review={reviewOf(finding)} />)}
                </ul>
              </details>
            )}
          </section>
        </div>
      ) : (
        <section className="panel">
          <div className="panel-head"><div><p className="kicker">To check · 도구 판정 기준</p><h3 className="font-semibold">확인할 내용</h3><p className="text-xs text-neutral-600">확인필요에는 동의서에서 볼 내용만 적었습니다. '점검 안 함'은 여기에 없습니다.</p></div></div>
          {interview.length === 0 && <p className="p-6 text-center text-neutral-500">{unassessed ? '점검한 동의가 없어 질의를 만들지 못했습니다.' : '확인필요 사항이 없습니다.'}</p>}
          <ol className="divide-y divide-line">
            {interview.map((finding, index) => (
              <li key={finding.id} className="grid gap-2 px-4 py-3 md:grid-cols-[220px_1fr_1fr]">
                <div><span className="font-mono text-xs text-neutral-500">{index + 1}. {finding.rule_id}</span><strong className="block">{finding.title}</strong><div className="mt-1 flex flex-wrap gap-1"><StatusBadge status={finding.status} />{blockLabel(finding.consent_block_id) && <span className="chip">{blockLabel(finding.consent_block_id)}</span>}</div></div>
                <div><p className="kicker">{finding.status === 'needs_review' ? '동의서에서 확인할 내용' : '질의'}</p><ul className="list-disc pl-4">{(finding.status === 'needs_review' ? finding.look_at : finding.audit_questions).map((question) => <li key={question}>{question}</li>)}</ul><p className="mt-1 text-xs text-neutral-600">{finding.reason}</p></div>
                {finding.status !== 'needs_review' && <div><p className="kicker">요청 증빙</p><ul className="list-disc pl-4">{finding.evidence_required.map((item) => <li key={item}>{item}</li>)}</ul></div>}
              </li>
            ))}
          </ol>
        </section>
      )}
    </div>
  )
}
