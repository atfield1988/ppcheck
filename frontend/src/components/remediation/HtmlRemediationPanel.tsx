import { useEffect, useState } from 'react'
import { Download, WandSparkles } from 'lucide-react'
import { api, errorMessage } from '../../api/client'
import { useAuditStore } from '../../store/useAuditStore'
import type { HtmlArtifact, HtmlFieldPlan } from '../../types/audit'

export function HtmlRemediationPanel() {
  const { analysis, blocks, meta } = useAuditStore()
  const candidates = blocks.filter((block) => !block.is_master)
  const [blockId, setBlockId] = useState<string | null>(null)
  const [caseId, setCaseId] = useState<string | null>(null)
  const [plan, setPlan] = useState<HtmlFieldPlan | null>(null)
  const [values, setValues] = useState<Record<string, string>>({})
  const [artifact, setArtifact] = useState<HtmlArtifact | null>(null)
  const [html, setHtml] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [working, setWorking] = useState(false)
  const finished = analysis?.status === 'needs_review' || analysis?.status === 'completed'
  const activeBlock = blockId ?? candidates[0]?.id ?? null

  useEffect(() => {
    if (!analysis || !finished) return
    let cancelled = false
    setArtifact(null)
    setHtml('')
    api.htmlFields(analysis.id, activeBlock, caseId)
      .then((result) => { if (!cancelled) { setPlan(result); setValues(Object.fromEntries(result.fields.map((field) => [field.key, field.detected_value]))); setError(null) } })
      .catch((reason) => { if (!cancelled) { setPlan(null); setError(errorMessage(reason)) } })
    return () => { cancelled = true }
  }, [analysis?.id, analysis?.result_hash, finished, activeBlock, caseId])

  if (!analysis || !finished) return <div className="panel p-8 text-center text-neutral-500">분석이 끝난 뒤에 양호 HTML을 만들 수 있습니다.</div>

  const generate = async () => {
    if (!plan || !meta) return
    setWorking(true)
    setError(null)
    try {
      const created = await api.generateHtml(analysis.id, { template_version: meta.template_version, fields: values, consent_block_id: activeBlock, target_case_id: plan.case_id })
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
          <label className="block text-xs text-neutral-600">대상 블록
            <select className="field mt-1" value={activeBlock ?? ''} onChange={(event) => { setBlockId(event.target.value || null); setCaseId(null) }}>
              {candidates.length === 0 && <option value="">블록 없음</option>}
              {candidates.map((block) => <option key={block.id} value={block.id}>{block.order_index + 1}. {block.header_text}</option>)}
            </select>
          </label>
          <label className="block text-xs text-neutral-600">만들 문서의 Case (유형 A 안내 / B 필수 / C 선택)
            <select className="field mt-1" value={plan?.case_id ?? ''} onChange={(event) => setCaseId(event.target.value)}>
              {(meta?.cases ?? []).map((item) => <option key={item.case_id} value={item.case_id}>{item.case_id} · {item.title}</option>)}
            </select>
          </label>
          {plan?.fields.map((field) => (
            <label key={field.key} className="block text-xs text-neutral-600">{field.label}{field.emphasis && <span className="ml-1 text-accent">· 강조 표시 대상</span>}
              <textarea className="field mt-1 min-h-[56px]" value={values[field.key] ?? ''} placeholder={`비워 두면 [입력 필요: ${field.label}] 로 남습니다`} onChange={(event) => setValues({ ...values, [field.key]: event.target.value })} />
            </label>
          ))}
          <p className="text-xs text-neutral-500">화면에서 탐지한 값을 미리 채웠습니다. 값을 지어내지 않으며, 비어 있는 항목은 플레이스홀더로 남습니다.</p>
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
