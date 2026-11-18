import { useMemo, useState } from 'react'
import { ClipboardList, FileDown, Table2 } from 'lucide-react'
import { api } from '../../api/client'
import { useAuditStore } from '../../store/useAuditStore'
import type { Finding, FindingStatus } from '../../types/audit'
import { STATUS_LABEL, StatusBadge } from '../StatusBadge'

const FILTERS: (FindingStatus | 'all')[] = ['all', 'violation', 'deficient', 'needs_review', 'conforming', 'not_applicable']

function FindingCard({ finding, blockLabel }: { finding: Finding; blockLabel: string | null }) {
  const showEvidence = useAuditStore((state) => state.showEvidence)
  return (
    <li className="px-4 py-3">
      <div className="flex flex-wrap items-center gap-2">
        <StatusBadge status={finding.status} />
        <span className="font-mono text-xs">{finding.rule_id}</span>
        <strong>{finding.title}</strong>
        {blockLabel && <span className="chip">{blockLabel}</span>}
        <span className="chip text-neutral-500">{finding.automation_level === 'manual' ? '수동 확인 규칙' : '자동 점검'}</span>
        {finding.evidence.length > 0 && <button className="ml-auto text-xs text-accent underline" onClick={() => showEvidence(finding.evidence)}>좌표 근거 보기</button>}
      </div>
      <p className="mt-1.5">{finding.reason}</p>
      {finding.evidence.length > 0 && <ul className="mt-1 space-y-0.5 text-xs text-neutral-600">{finding.evidence.slice(0, 5).map((item, index) => <li key={item.region_id ?? `area-${index}`}>{item.page_index + 1}장 [{item.bbox.map((value) => Math.round(value)).join(', ')}] {item.kind === 'search_area' ? '탐색 범위(이 안에서 찾지 못함)' : `“${item.quote || '체크박스'}”`}</li>)}</ul>}
      {finding.recommendation && <p className="mt-1 text-xs text-neutral-600"><b>충족 조건</b> {finding.recommendation}</p>}
      <p className="mt-1 text-xs text-neutral-500">근거: {finding.legal_basis} · ISMS-P {finding.isms_p_controls.join(', ')}</p>
    </li>
  )
}

export function IsmsMatrixTable() {
  const { summary, findings, blocks, meta, analysis } = useAuditStore()
  const [view, setView] = useState<'matrix' | 'interview'>('matrix')
  const [status, setStatus] = useState<FindingStatus | 'all'>('all')
  const [control, setControl] = useState<string | null>(null)
  const [query, setQuery] = useState('')
  const [hideEmpty, setHideEmpty] = useState(true)

  const blockLabel = (blockId: string | null) => { const block = blocks.find((item) => item.id === blockId); return block ? `블록 ${block.order_index + 1}` : null }
  const filtered = useMemo(() => findings.filter((finding) => (status === 'all' ? finding.status !== 'not_applicable' || !hideEmpty : finding.status === status) && (!control || finding.isms_p_controls.includes(control)) && (!query.trim() || `${finding.rule_id} ${finding.title} ${finding.reason}`.toLowerCase().includes(query.trim().toLowerCase()))), [findings, status, control, query, hideEmpty])
  const rows = hideEmpty ? summary.filter((item) => item.status !== 'not_applicable') : summary
  const interview = findings.filter((finding) => finding.status === 'needs_review' || finding.status === 'violation' || finding.status === 'deficient')

  if (findings.length === 0) return <div className="panel p-8 text-center text-neutral-500">분석 결과가 없습니다.</div>

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <button className={view === 'matrix' ? 'btn-primary' : 'btn'} onClick={() => setView('matrix')}><Table2 size={15} />ISMS-P 집계와 규칙별 판정</button>
        <button className={view === 'interview' ? 'btn-primary' : 'btn'} onClick={() => setView('interview')}><ClipboardList size={15} />현장 인터뷰 질의서 ({interview.length})</button>
        {analysis && <a className="btn" href={api.reportUrl(analysis.id, 'html')} download={`audit_report_${analysis.id.slice(0, 8)}.html`}><FileDown size={15} />점검 보고서(HTML)</a>}
        {analysis && <a className="btn" href={api.reportUrl(analysis.id, 'csv')} download={`audit_report_${analysis.id.slice(0, 8)}.csv`}><FileDown size={15} />판정표(CSV)</a>}
        <label className="ml-auto flex items-center gap-1.5 text-xs"><input type="checkbox" checked={hideEmpty} onChange={(event) => setHideEmpty(event.target.checked)} />해당없음 숨기기</label>
        {view === 'interview' && <button className="btn" onClick={() => window.print()}>인쇄</button>}
      </div>
      {meta?.isms_p_mapping.status === 'draft_needs_auditor_review' && <p className="rounded border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">규칙과 ISMS-P 세부점검항목의 연결은 초안입니다(심사원 검토 전). 카탈로그 상태: {meta.catalog_status}</p>}

      {view === 'matrix' ? (
        <div className="grid gap-4 xl:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
          <section className="panel overflow-hidden">
            <div className="panel-head"><div><p className="kicker">ISMS-P roll-up · 위반 &gt; 미흡 &gt; 확인필요 &gt; 적합</p><h3 className="font-semibold">세부점검항목별 상태</h3></div>{control && <button className="btn" onClick={() => setControl(null)}>필터 해제</button>}</div>
            <div className="max-h-[70vh] overflow-auto">
              <table className="w-full border-collapse text-left">
                <thead className="sticky top-0 bg-paper text-xs text-neutral-600"><tr><th className="px-3 py-2">항목</th><th className="px-3 py-2">주요 확인사항</th><th className="px-3 py-2">상태</th><th className="px-3 py-2 text-right">규칙</th></tr></thead>
                <tbody>
                  {rows.map((item) => (
                    <tr key={item.control_id} className={`cursor-pointer border-t border-line align-top ${control === item.control_id ? 'bg-blue-50' : 'hover:bg-neutral-50'}`} onClick={() => setControl(control === item.control_id ? null : item.control_id)}>
                      <td className="whitespace-nowrap px-3 py-2 font-mono text-xs">{item.control_id}</td>
                      <td className="px-3 py-2"><strong className="block text-xs">{item.title}</strong><span className="text-xs text-neutral-600">{item.check_item}</span></td>
                      <td className="px-3 py-2"><StatusBadge status={item.status} /></td>
                      <td className="px-3 py-2 text-right text-xs text-neutral-600" title={item.rule_ids.join(', ')}>{item.rule_ids.length}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
          <section className="panel overflow-hidden">
            <div className="panel-head">
              <div><p className="kicker">Findings · {filtered.length}</p><h3 className="font-semibold">규칙별 판정{control ? ` — ${control}` : ''}</h3></div>
              <input className="field max-w-[200px]" placeholder="규칙 ID·제목 검색" value={query} onChange={(event) => setQuery(event.target.value)} />
            </div>
            <div className="flex flex-wrap gap-1 border-b border-line px-4 py-2">
              {FILTERS.map((item) => <button key={item} className={`rounded border px-2 py-0.5 text-xs ${status === item ? 'border-ink bg-ink text-white' : 'border-line'}`} onClick={() => setStatus(item)}>{item === 'all' ? '전체' : STATUS_LABEL[item]} {item === 'all' ? '' : findings.filter((finding) => finding.status === item).length}</button>)}
            </div>
            <ul className="max-h-[64vh] divide-y divide-line overflow-auto">
              {filtered.length === 0 && <li className="p-6 text-center text-neutral-500">조건에 맞는 판정이 없습니다.</li>}
              {filtered.map((finding) => <FindingCard key={finding.id} finding={finding} blockLabel={blockLabel(finding.consent_block_id)} />)}
            </ul>
          </section>
        </div>
      ) : (
        <section className="panel">
          <div className="panel-head"><div><p className="kicker">Interview sheet</p><h3 className="font-semibold">현장 확인 질의와 요청 증빙</h3></div></div>
          <ol className="divide-y divide-line">
            {interview.map((finding, index) => (
              <li key={finding.id} className="grid gap-2 px-4 py-3 md:grid-cols-[220px_1fr_1fr]">
                <div><span className="font-mono text-xs text-neutral-500">{index + 1}. {finding.rule_id}</span><strong className="block">{finding.title}</strong><div className="mt-1 flex flex-wrap gap-1"><StatusBadge status={finding.status} />{blockLabel(finding.consent_block_id) && <span className="chip">{blockLabel(finding.consent_block_id)}</span>}</div></div>
                <div><p className="kicker">질의</p><ul className="list-disc pl-4">{finding.audit_questions.map((question) => <li key={question}>{question}</li>)}</ul><p className="mt-1 text-xs text-neutral-600">{finding.reason}</p></div>
                <div><p className="kicker">요청 증빙</p><ul className="list-disc pl-4">{finding.evidence_required.map((item) => <li key={item}>{item}</li>)}</ul></div>
              </li>
            ))}
          </ol>
        </section>
      )}
    </div>
  )
}
