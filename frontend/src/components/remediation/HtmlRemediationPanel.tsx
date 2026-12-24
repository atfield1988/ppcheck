import { useEffect, useMemo, useState } from 'react'
import { Download, WandSparkles } from 'lucide-react'
import { api, errorMessage } from '../../api/client'
import { useAuditStore } from '../../store/useAuditStore'
import type { HtmlArtifact, HtmlFieldPlan, HtmlTarget } from '../../types/audit'
import { StatusBadge } from '../StatusBadge'

export function HtmlRemediationPanel() {
  const { analysis, blocks, meta } = useAuditStore()
  const candidates = blocks.filter((block) => !block.is_master)
  const [blockId, setBlockId] = useState<string | null>(null)
  const [caseId, setCaseId] = useState<string | null>(null)  // 사용자가 직접 고른 Case 만. 고르지 않으면 서버가 정한다
  const [combined, setCombined] = useState<string[] | null>(null)  // 안내문 한 장으로 합칠 블록들
  const [combinable, setCombinable] = useState<string[]>([])
  const [plan, setPlan] = useState<HtmlFieldPlan | null>(null)
  const [values, setValues] = useState<Record<string, string>>({})
  const [artifact, setArtifact] = useState<HtmlArtifact | null>(null)
  const [html, setHtml] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [working, setWorking] = useState(false)
  const finished = analysis?.status === 'needs_review' || analysis?.status === 'completed'
  const activeBlock = candidates.find((block) => block.id === blockId)?.id ?? candidates[0]?.id ?? null
  const target = useMemo<HtmlTarget>(
    () => (combined ? { consent_block_ids: combined } : { ...(activeBlock ? { consent_block_id: activeBlock } : {}), ...(caseId ? { target_case_id: caseId } : {}) }),
    [combined, activeBlock, caseId],
  )

  useEffect(() => { setBlockId(null); setCaseId(null); setCombined(null); setCombinable([]) }, [analysis?.id])

  useEffect(() => {
    if (!analysis || !finished) return
    let cancelled = false
    setArtifact(null)
    setHtml('')
    setPlan(null)  // 대상이 바뀌면 앞 대상의 입력값으로 만들지 않는다
    if (target.consent_block_ids?.length === 0) return
    api.htmlFields(analysis.id, target)
      .then((result) => { if (!cancelled) { setPlan(result); setCombinable(result.combinable_block_ids); setValues(Object.fromEntries(result.fields.map((field) => [field.key, field.value]))); setError(null) } })
      .catch((reason) => { if (!cancelled) { setPlan(null); setError(errorMessage(reason)) } })
    return () => { cancelled = true }
  }, [analysis?.id, analysis?.result_hash, finished, target])

  if (!analysis || !finished) return <div className="panel p-8 text-center text-neutral-500">분석이 끝난 뒤에 양호 HTML을 만들 수 있습니다.</div>

  const generate = async () => {
    if (!plan || !meta) return
    setWorking(true)
    setError(null)
    try {
      const created = await api.generateHtml(analysis.id, { template_version: meta.template_version, fields: values, ...target })
      setArtifact(created)
      setHtml(await api.downloadText(created.download_url))
    } catch (reason) {
      setError(errorMessage(reason))
    } finally {
      setWorking(false)
    }
  }

  return (
    <div className="grid gap-4 xl:grid-cols-[420px_1fr]">
      <section className="panel">
        <div className="panel-head"><div><p className="kicker">Remediation input</p><h3 className="font-semibold">누락 슬롯 보완</h3></div></div>
        <div className="space-y-3 p-4">
          {combinable.length >= 2 && (
            <fieldset className="rounded border border-line p-2 text-xs text-neutral-600">
              <label className="flex items-center gap-2 font-medium"><input type="checkbox" checked={combined !== null} onChange={(event) => setCombined(event.target.checked ? combinable : null)} />안내문 한 장으로 합치기</label>
              {combined === null
                ? <p className="mt-1 text-neutral-500">안내문이거나 안내문으로 바꿀 블록 {combinable.length}개를 표 하나로 합칠 수 있습니다.</p>
                : candidates.filter((block) => combinable.includes(block.id)).map((block) => (
                  <label key={block.id} className="mt-1 flex items-start gap-2"><input type="checkbox" className="mt-0.5" checked={combined.includes(block.id)}
                    onChange={(event) => setCombined(combinable.filter((id) => (id === block.id ? event.target.checked : combined.includes(id))))} />{block.order_index + 1}. {block.header_text}</label>
                ))}
              {combined?.length === 0 && <p className="mt-1 text-red-700">합칠 블록을 고르세요.</p>}
            </fieldset>
          )}
          {combined === null && <><label className="block text-xs text-neutral-600">대상 블록
            <select className="field mt-1" value={activeBlock ?? ''} onChange={(event) => { setBlockId(event.target.value || null); setCaseId(null) }}>
              {candidates.length === 0 && <option value="">블록 없음</option>}
              {candidates.map((block) => <option key={block.id} value={block.id}>{block.order_index + 1}. {block.header_text}</option>)}
            </select>
          </label>
          <label className="block text-xs text-neutral-600">만들 문서의 Case (유형 A 안내 / B 필수 / C 선택)
            <select className="field mt-1" value={plan?.case_id ?? ''} onChange={(event) => setCaseId(event.target.value)}>
              {(meta?.cases ?? []).map((item) => <option key={item.case_id} value={item.case_id}>{item.case_id} · {item.title}</option>)}
            </select>
          </label></>}
          {plan?.attach_night && <p className="rounded border border-line bg-neutral-50 px-2 py-1.5 text-xs text-neutral-700">같은 화면의 야간 수신 동의를 이 문서 아래에 별도 동의로 붙입니다.</p>}
          {plan?.fields.map((field) => (
            <div key={field.key}>
              <label className="block text-xs text-neutral-600">{field.label}{field.emphasis && <span className="ml-1 text-accent">· 강조 표시 대상</span>}
                <textarea className="field mt-1 min-h-[56px]" value={values[field.key] ?? ''} placeholder={`비워 두면 [입력 필요: ${field.label}] 로 남습니다`} onChange={(event) => setValues({ ...values, [field.key]: event.target.value })} />
              </label>
              {field.review && (
                <div className="mt-1 space-y-1 rounded border border-amber-300 bg-amber-50 px-2 py-1.5 text-xs text-amber-900">
                  <p className="flex items-start gap-2"><StatusBadge status={field.review.status} /><span>원래 문구: {field.review.original || '(빈 칸)'}</span></p>
                  {field.review.reasons.map((reason) => <p key={`${reason.rule_id}-${reason.reason}`}>{reason.rule_id ? `${reason.rule_id}: ` : ''}{reason.reason}</p>)}
                </div>
              )}
            </div>
          ))}
          <p className="text-xs text-neutral-500">화면에서 읽은 값을 미리 채웠습니다. 위반·미흡으로 지적된 값은 비워 두고 원래 문구와 사유를 보여 줍니다. 비우거나 고친 내용은 그대로 문서에 반영되고, 빈 항목은 [입력 필요]로 남습니다.</p>
          {error && <p className="rounded border border-red-200 bg-red-50 px-2 py-1.5 text-xs text-red-700">{error}</p>}
          <button className="btn-primary w-full justify-center" disabled={!plan || working} onClick={() => void generate()}><WandSparkles size={15} />{working ? '생성 중' : '양호 HTML 생성'}</button>
        </div>
      </section>
      <section className="panel flex min-h-[560px] flex-col">
        <div className="panel-head">
          <div><p className="kicker">Preview · sandbox</p><h3 className="font-semibold">미리보기{artifact ? ` — ${artifact.case_id} · ${artifact.template}` : ''}</h3></div>
          {artifact && <a className="btn" href={artifact.download_url} download={`consent_${artifact.case_id}_${artifact.id.slice(0, 8)}.html`}><Download size={15} />.html 다운로드</a>}
        </div>
        {artifact && artifact.placeholders.length > 0 && <p className="border-b border-line bg-amber-50 px-4 py-2 text-xs text-amber-900">입력이 필요한 항목 {artifact.placeholders.length}개: {artifact.placeholders.map((key) => plan?.fields.find((field) => field.key === key)?.label ?? key).join(', ')}</p>}
        {html ? <iframe title="양호 HTML 미리보기" sandbox="" srcDoc={html} className="min-h-0 w-full flex-1 bg-white" /> : <div className="flex flex-1 items-center justify-center p-8 text-neutral-500">왼쪽에서 내용을 확인하고 ‘양호 HTML 생성’을 누르세요.</div>}
        <p className="border-t border-line px-4 py-2 text-xs text-neutral-500">체크박스는 항상 미선택 상태로 만들고, 법정 중요 고지사항은 강조 표시합니다. 생성물은 초안이며 검토 후 사용합니다.</p>
      </section>
    </div>
  )
}
