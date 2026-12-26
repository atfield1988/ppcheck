import { useEffect, useState } from 'react'
import { Flag, Layers3 } from 'lucide-react'
import { useAuditStore } from '../../store/useAuditStore'
import type { ConsentBlock, CorrectionChanges, EmphasisFlag, Region, ShownStatus, SlotType } from '../../types/audit'
import { ConsentInputFields, inputLabel } from '../ConsentInputFields'
import { STATUS_LABEL, StatusBadge, shownStatus } from '../StatusBadge'

const FLAGS: [EmphasisFlag, string][] = [['is_larger', '크게'], ['is_bold', '굵게'], ['color_highlight', '색'], ['has_underline', '밑줄']]
const SLOT_ORDER: SlotType[] = ['purpose', 'items', 'retention_period', 'recipient', 'provision_purpose', 'refusal_right', 'disadvantage', 'legal_basis', 'overseas_country', 'overseas_method']
const ORDER: ShownStatus[] = ['violation', 'deficient', 'needs_review', 'conforming', 'not_checked', 'not_applicable']
const OPEN: ShownStatus[] = ['violation', 'deficient', 'needs_review']

/** 원본 캡처에서 그 줄의 자리만 잘라 보여 준다. 읽은 글자와 바로 견줄 수 있게 위아래로 여유를 둔다. */
function LineCapture({ region }: { region: Region }) {
  const { assets, analysis } = useAuditStore()
  const page = (analysis?.pages ?? []).find((item) => item.page_index === region.page_index)
  const asset = assets.find((item) => item.id === region.asset_id)
  if (!page || !asset) return null
  const [x1, y1, x2, y2] = region.bbox
  const pad = Math.max(8, (y2 - y1) * 0.6)
  const left = Math.max(0, x1 - pad)
  const top = Math.max(0, y1 - pad)
  const width = Math.min(page.width, x2 + pad) - left
  const height = Math.min(page.height, y2 + pad) - top
  const share = (value: number, whole: number) => `${(value / whole) * 100}%`
  return (
    <div data-testid="line-capture" className="relative w-full overflow-hidden rounded border border-line bg-white" style={{ aspectRatio: `${width} / ${height}`, maxWidth: `${Math.round(width * 1.5)}px` }}>
      <img src={asset.url} alt={`원본 캡처 ${region.page_index + 1}장에서 이 줄이 있는 자리`} className="absolute max-w-none" draggable={false} style={{ width: share(page.width, width), left: share(-left, width), top: share(-top, height) }} />
      <span className="pointer-events-none absolute border border-red-500" style={{ left: share(x1 - left, width), top: share(y1 - top, height), width: share(x2 - x1, width), height: share(y2 - y1, height) }} />
    </div>
  )
}

/** 다시 평가해서 달라진 판정 */
function ChangeResult({ title, changes, testId }: { title: string; changes: CorrectionChanges; testId: string }) {
  const { blocks } = useAuditStore()
  const place = (blockId: string | null) => { const block = blocks.find((item) => item.id === blockId); return block ? `블록 ${block.order_index + 1} · ` : '' }
  const label = (status: ShownStatus | null) => (status ? STATUS_LABEL[status] : '없음')
  return (
    <div role="status" data-testid={testId} className="rounded border border-blue-200 bg-blue-50 p-2 text-xs text-blue-900">
      <strong>{title}</strong>{' '}
      {changes.findings.length ? `바뀐 판정 ${changes.findings.length}건:` : '바뀐 판정은 없습니다.'}
      {changes.findings.length > 0 && <ul className="mt-1 list-disc pl-4">{changes.findings.map((item) => <li key={`${item.rule_id}-${item.consent_block_id}`}>{place(item.consent_block_id)}<span className="font-mono">{item.rule_id}</span> {item.title}: {label(item.before)} → <strong>{label(item.after)}</strong></li>)}</ul>}
      {changes.reason_only > 0 && <p className="mt-1">판정은 그대로이고 사유만 바뀐 것 {changes.reason_only}건</p>}
    </div>
  )
}

/** 동의마다 바꾸는 동의 체크박스 입력. 바꾸면 규칙만 다시 평가한다. */
function BlockConsentInput({ block, pages }: { block: ConsentBlock; pages: number[] }) {
  const { analysis, busy, inputResult, saveConsentInput } = useAuditStore()
  if (!block.takes_consent_input) return null
  const given = (analysis?.pages ?? []).filter((page) => pages.includes(page.page_index))
  const capture = given.map((page) => (given.length > 1 ? `${page.page_index + 1}장 ` : '') + inputLabel(page)).join(', ')
  const own = block.consent_control ? { consent_control: block.consent_control, initial_state: block.initial_state ?? 'unknown' as const } : null
  return (
    <div className="space-y-1.5" data-testid="block-consent-input">
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-xs text-neutral-600">동의 체크박스</span>
        <ConsentInputFields value={own} onChange={(value) => void saveConsentInput(block.id, value)} label="이 동의의" follow={`캡처 입력 따름(${capture || '모름'})`} disabled={busy !== null} />
        {own && <span className="chip border-blue-200 bg-blue-50 text-blue-700">이 동의만 바꿈</span>}
      </div>
      {inputResult?.blockId === block.id && <ChangeResult title="입력을 저장하고 다시 평가했습니다." changes={inputResult.changes} testId="input-result" />}
    </div>
  )
}

/** 신뢰도가 낮은 줄의 '읽은 글자가 맞음' 단추와 그 취소, 그래서 달라진 판정. 한 줄씩만 확인한다. */
function LetterCheck({ region }: { region: Region }) {
  const { confirmLetters, letterResult, busy } = useAuditStore()
  const result = letterResult?.regionId === region.id ? letterResult : null
  if (region.letters !== 'unsure' && region.letters !== 'confirmed') return null
  return (
    <div className="mt-1.5 space-y-1.5 pl-6 text-xs">
      {region.letters === 'unsure' && (
        <div className="space-y-1.5 rounded border border-amber-300 bg-amber-50 p-2">
          <LineCapture region={region} />
          <div className="flex flex-wrap items-center gap-2">
            <button type="button" className="btn shrink-0" disabled={busy !== null} onClick={() => void confirmLetters(region.id, true)}>읽은 글자가 맞음</button>
            <span className="min-w-[200px] flex-1 text-amber-900">원본과 견주어 글자가 같을 때만 누르세요. 규칙을 다시 평가하며, 확인필요가 위반이나 미흡으로 바뀔 수도 있습니다. 글자가 다르면 위 칸에서 고치세요. 강조와 체크 상태는 확인한 것으로 보지 않습니다.</span>
          </div>
        </div>
      )}
      {region.letters === 'confirmed' && (
        <div className="flex flex-wrap items-center gap-2">
          <span className="chip border-emerald-300 bg-emerald-50 text-emerald-700">사람이 확인한 글자</span>
          <button type="button" className="text-accent underline disabled:opacity-50" disabled={busy !== null} onClick={() => void confirmLetters(region.id, false)}>확인 취소</button>
        </div>
      )}
      {result && <ChangeResult title={result.confirmed ? '글자를 확인하고 다시 평가했습니다.' : '확인을 취소하고 다시 평가했습니다.'} changes={result.changes} testId="letter-result" />}
    </div>
  )
}

function RegionRow({ region }: { region: Region }) {
  const { selectedRegionIds, highlightRegionIds, selectRegion, saveCorrection, busy } = useAuditStore()
  const [text, setText] = useState(region.text)
  useEffect(() => setText(region.text), [region.text])
  const selected = selectedRegionIds.includes(region.id)
  const features = region.visual_features
  const commit = () => { if (text !== region.text) void saveCorrection(region.id, { text }) }
  // 글자로 읽은 동의 수단(R4-2): '√동의' 같은 글자 체크(glyph), '예 / 아니오' 같은 글자 선택지(glyph_choice)도 상태를 지정한다
  const glyph = region.kind === 'text' && (features.control_type === 'glyph' || features.control_type === 'glyph_choice')
  const stateSelect = (label: string) => (
    <select className="field max-w-[190px]" disabled={busy !== null} aria-label={label} value={features.checked === true ? 'true' : features.checked === false ? 'false' : 'null'} onChange={(event) => void saveCorrection(region.id, { checked: event.target.value === 'null' ? null : event.target.value === 'true' })}>
      <option value="true">선택됨 (사전 선택 의심)</option><option value="false">미선택</option><option value="null">판정불가 · 확인필요</option>
    </select>
  )

  return (
    <li className={`px-3 py-2 ${selected ? 'bg-blue-50' : highlightRegionIds.includes(region.id) ? 'bg-red-50' : ''}`}>
      <div className="flex items-center gap-2">
        <input type="checkbox" className="h-4 w-4 shrink-0" checked={selected} onChange={() => selectRegion(region.id, true)} aria-label="영역 선택" />
        {region.kind === 'control' ? (
          <>
            <span className="chip shrink-0" title={features.control_type === 'check_icon' ? '테두리 없는 체크 표시 — 선택 상태를 화면에서 알 수 없어 판정불가로 둔다' : undefined}>{features.control_type === 'toggle' ? '토글' : features.control_type === 'round' ? '원형 체크' : features.control_type === 'check_icon' ? '체크 아이콘' : '체크박스'}</span>
            {stateSelect('체크박스 상태')}
          </>
        ) : (
          <input className="field" value={text} disabled={busy !== null} aria-label="OCR 텍스트" onChange={(event) => setText(event.target.value)} onBlur={commit} onKeyDown={(event) => { if (event.key === 'Enter') event.currentTarget.blur(); if (event.key === 'Escape') setText(region.text) }} />
        )}
      </div>
      {glyph && (
        <div className="mt-1.5 flex items-center gap-2 pl-6">
          <span className="chip shrink-0" title="OCR이 글자로 읽은 동의 수단">{features.control_type === 'glyph' ? '글자 체크' : '글자 선택지'}</span>
          {stateSelect(features.control_type === 'glyph' ? '글자 체크 상태' : '글자 선택지 상태')}
        </div>
      )}
      {region.kind === 'text' && (
        <div className="mt-1.5 flex flex-wrap items-center gap-1 pl-6 text-xs">
          {FLAGS.map(([flag, label]) => <button key={flag} type="button" disabled={busy !== null} aria-pressed={!!features[flag]} className={`rounded border px-1.5 py-0.5 ${features[flag] ? 'border-fuchsia-500 bg-fuchsia-50 text-fuchsia-800' : 'border-line text-neutral-500'}`} onClick={() => void saveCorrection(region.id, { [flag]: !features[flag] })}>{label}</button>)}
          <span className="ml-1 font-mono text-[11px] text-neutral-500">크기 {features.font_scale_ratio?.toFixed(2)}× · 획 {features.stroke_density?.toFixed(2)}× · ΔE {features.color_distance?.toFixed(0)}</span>
          {region.letters === 'unsure' && <span className="chip border-amber-300 bg-amber-50 text-amber-800">OCR 신뢰도 낮음 {region.confidence.toFixed(2)}</span>}
          {region.corrected && <span className="chip border-blue-200 bg-blue-50 text-blue-700" title={`원문: ${region.original_text}`}>수정됨</span>}
        </div>
      )}
      <LetterCheck region={region} />
    </li>
  )
}

export function BlockInspectorList() {
  const { meta, blocks, regions, slots, findings, selectedBlockId, selectedRegionIds, selectBlock, tagSlot, saveCorrection, showEvidence, busy } = useAuditStore()
  const block = blocks.find((item) => item.id === selectedBlockId) ?? null
  const blockRegions = block ? block.region_ids.map((id) => regions.find((region) => region.id === id)).filter((region): region is Region => !!region) : []
  const blockSlots = slots.filter((slot) => slot.consent_block_id === selectedBlockId)
  const blockFindings = findings.filter((finding) => finding.consent_block_id === selectedBlockId && OPEN.includes(shownStatus(finding)))
  const leftOut = findings.filter((finding) => finding.consent_block_id === selectedBlockId && finding.not_checked).length
  const selectedOutside = selectedRegionIds.filter((id) => regions.find((region) => region.id === id)?.consent_block_id !== selectedBlockId)
  const worst = (blockId: string): ShownStatus | null => findings.filter((finding) => finding.consent_block_id === blockId).map(shownStatus).sort((a, b) => ORDER.indexOf(a) - ORDER.indexOf(b))[0] ?? null

  return (
    <section className="panel flex min-h-0 flex-col">
      <div className="panel-head"><div><p className="kicker">Consent blocks · {blocks.length}</p><h3 className="font-semibold">동의 블록 검수</h3></div></div>
      <div className="min-h-0 flex-1 overflow-auto">
        <ul className="divide-y divide-line border-b border-line">
          {blocks.map((item) => {
            const status = worst(item.id)
            return (
              <li key={item.id}>
                <button className={`flex w-full items-center gap-3 px-4 py-2.5 text-left ${item.id === selectedBlockId ? 'bg-blue-50' : 'hover:bg-neutral-50'}`} onClick={() => selectBlock(item.id)}>
                  <span className="font-mono text-xs text-neutral-500">{String(item.order_index + 1).padStart(2, '0')}</span>
                  <span className="min-w-0 flex-1"><strong className="block truncate">{item.header_text || '(제목 없음)'}</strong><span className="text-xs text-neutral-500">{item.is_master ? '전체 동의 컨트롤 · 규칙 평가 제외' : `${item.document_type} · ${item.case_ids.join(', ') || 'Case 없음'} · 영역 ${item.region_ids.length}개`}</span></span>
                  {status && <StatusBadge status={status} />}
                </button>
              </li>
            )
          })}
        </ul>

        {block && !block.is_master && (
          <div className="space-y-3 p-4">
            <div className="flex flex-wrap items-center gap-2">
              <label className="text-xs text-neutral-600" htmlFor="case-select">심사 Case</label>
              <select id="case-select" className="field max-w-[320px]" disabled={busy !== null || blockRegions.length === 0} value={block.primary_case ?? ''} onChange={(event) => { const header = blockRegions.find((region) => region.kind === 'text'); if (header && event.target.value) void saveCorrection(header.id, { case_id: event.target.value }) }}>
                {!block.primary_case && <option value="">선택</option>}
                {(meta?.cases ?? []).map((item) => <option key={item.case_id} value={item.case_id}>{item.case_id} · {item.title}</option>)}
              </select>
            </div>
            <BlockConsentInput block={block} pages={[...new Set(blockRegions.map((region) => region.page_index))]} />
            {block.routing_notes.map((note) => <p key={note} className="rounded border border-amber-200 bg-amber-50 px-2 py-1 text-xs text-amber-900">{note}</p>)}

            <div className="rounded-md border border-line">
              <div className="flex items-center gap-2 border-b border-line px-3 py-2"><Layers3 size={15} /><strong>슬롯</strong><span className="text-xs text-neutral-500">영역을 고른 뒤 슬롯 이름을 누르면 수동 지정됩니다(자동 탐지보다 우선)</span></div>
              <div className="flex flex-wrap gap-1.5 p-3">
                {SLOT_ORDER.map((type) => {
                  const slot = blockSlots.find((item) => item.slot_type === type)
                  return <button key={type} type="button" disabled={busy !== null || selectedRegionIds.length === 0} title={slot ? `${slot.source === 'manual' ? '수동' : '자동'}: ${slot.value}` : '미탐지'} className={`rounded border px-2 py-1 text-xs disabled:cursor-not-allowed ${slot ? (slot.source === 'manual' ? 'border-blue-400 bg-blue-50 text-blue-800' : 'border-emerald-400 bg-emerald-50 text-emerald-800') : 'border-dashed border-neutral-300 text-neutral-500'}`} onClick={() => void tagSlot(type)}>{meta?.slot_labels[type] ?? type}{slot ? ' ✓' : ''}</button>
                })}
              </div>
              {blockSlots.length > 0 && <dl className="divide-y divide-line border-t border-line text-xs">{blockSlots.map((slot) => <div key={slot.id} className="grid grid-cols-[130px_1fr] gap-2 px-3 py-1.5"><dt className="text-neutral-500">{meta?.slot_labels[slot.slot_type] ?? slot.slot_type}</dt><dd className="break-words">{slot.value || '(값 없음)'}</dd></div>)}</dl>}
              {selectedOutside.length > 0 && <div className="border-t border-line p-3"><button className="btn" disabled={busy !== null} onClick={() => { void (async () => { for (const id of selectedOutside) await saveCorrection(id, { consent_block_id: block.id }) })() }}><Flag size={14} />선택한 {selectedOutside.length}개 영역을 이 블록으로 옮기기</button></div>}
            </div>

            {blockFindings.length > 0 && (
              <ul className="space-y-1.5">
                {blockFindings.map((finding) => (
                  <li key={finding.id} className="rounded-md border border-line px-3 py-2">
                    <div className="flex items-center gap-2"><StatusBadge status={finding.status} /><span className="font-mono text-xs">{finding.rule_id}</span><strong className="min-w-0 flex-1 truncate">{finding.title}</strong>{finding.evidence.length > 0 && <button className="text-xs text-accent underline" onClick={() => showEvidence(finding.evidence)}>좌표 근거 보기</button>}</div>
                    <p className="mt-1 text-xs text-neutral-700">{finding.reason}</p>
                  </li>
                ))}
              </ul>
            )}
            {leftOut > 0 && <p className="text-xs text-neutral-500">점검 안 함 {leftOut}건은 'ISMS-P 결과' 화면의 접힌 목록에 있습니다.</p>}

            <ul className="divide-y divide-line rounded-md border border-line">{blockRegions.map((region) => <RegionRow key={region.id} region={region} />)}</ul>
          </div>
        )}
      </div>
    </section>
  )
}
