import { useEffect, useRef } from 'react'
import { useAuditStore } from '../../store/useAuditStore'
import type { Region } from '../../types/audit'

/** 원본 픽셀 bbox 를 이미지 크기에 대한 백분율로 그리므로 창 크기가 바뀌어도 좌표가 어긋나지 않는다. */
function boxStyle(region: Region, width: number, height: number) {
  const [x1, y1, x2, y2] = region.bbox
  return { left: `${(x1 / width) * 100}%`, top: `${(y1 / height) * 100}%`, width: `${((x2 - x1) / width) * 100}%`, height: `${((y2 - y1) / height) * 100}%` }
}

function tone(region: Region, selected: boolean, inBlock: boolean): string {
  if (selected) return 'border-accent bg-blue-500/20'
  if (region.kind === 'control') {
    const checked = region.visual_features.checked
    return checked === true ? 'border-red-500 bg-red-500/15' : checked === null ? 'border-amber-500 bg-amber-400/20' : 'border-emerald-600 bg-emerald-500/10'
  }
  if (!inBlock) return 'border-neutral-300/70 hover:border-neutral-500'
  return region.visual_features.is_emphasized ? 'border-fuchsia-500 bg-fuchsia-400/10' : 'border-sky-500/70 hover:bg-sky-400/10'
}

export function ImageOverlayCanvas() {
  const { assets, analysis, regions, pageIndex, setPage, selectedBlockId, selectedRegionIds, highlightRegionIds, searchArea, selectRegion, clearSelection } = useAuditStore()
  const pulse = useRef<HTMLButtonElement | null>(null)
  const pages = analysis?.pages ?? []
  const page = pages[Math.min(pageIndex, Math.max(0, pages.length - 1))]
  const asset = assets.find((item) => item.id === page?.asset_id)

  useEffect(() => { pulse.current?.scrollIntoView({ block: 'center', behavior: 'smooth' }) }, [highlightRegionIds, pageIndex])

  if (!page || !asset) return <div className="panel p-8 text-center text-neutral-500">분석 결과가 없습니다. 프로젝트 개요에서 캡처를 올리고 분석을 실행하세요.</div>
  const visible = regions.filter((region) => region.page_index === page.page_index)
  let firstPulse = true

  return (
    <section className="panel flex min-h-0 flex-col">
      <div className="panel-head">
        <div><p className="kicker">Capture · {page.width} × {page.height}px</p><h3 className="font-semibold">화면 캡처와 탐지 영역</h3>
          {page.reading && <p className={`text-xs ${page.reading.garbled ? 'text-red-700' : 'text-neutral-500'}`}>읽은 줄 {page.reading.lines}{page.reading.mean_confidence !== null && ` · 평균 신뢰도 ${page.reading.mean_confidence.toFixed(2)}`} · 버린 줄 {page.reading.dropped_lines} · 어느 동의에도 배정되지 않은 줄 {page.reading.unassigned_lines}</p>}
        </div>
        <div className="flex items-center gap-1">
          {pages.map((item) => <button key={item.page_index} className={`rounded border px-2 py-1 text-xs ${item.page_index === page.page_index ? 'border-ink bg-ink text-white' : 'border-line'}`} onClick={() => setPage(item.page_index)}>{item.page_index + 1}장</button>)}
        </div>
      </div>
      <div className="flex flex-wrap gap-x-3 gap-y-1 border-b border-line px-4 py-2 text-xs text-neutral-600">
        <span><i className="mr-1 inline-block h-2.5 w-2.5 border border-fuchsia-500 bg-fuchsia-400/20" />강조된 텍스트</span>
        <span><i className="mr-1 inline-block h-2.5 w-2.5 border border-red-500 bg-red-500/20" />선택된 체크박스</span>
        <span><i className="mr-1 inline-block h-2.5 w-2.5 border border-emerald-600 bg-emerald-500/20" />미선택</span>
        <span><i className="mr-1 inline-block h-2.5 w-2.5 border border-amber-500 bg-amber-400/30" />판정불가</span>
        <span className="ml-auto">클릭: 선택 · Shift+클릭: 여러 개 선택</span>
      </div>
      <div className="min-h-0 flex-1 overflow-auto bg-neutral-100 p-3">
        <div className="relative mx-auto w-full max-w-[720px] select-none" onClick={clearSelection}>
          <img src={asset.url} alt={asset.filename} className="block w-full" draggable={false} />
          {searchArea && searchArea.page_index === page.page_index && (
            <div className="pointer-events-none absolute border-2 border-dashed border-red-600 bg-red-500/5" style={{ left: `${(searchArea.bbox[0] / page.width) * 100}%`, top: `${(searchArea.bbox[1] / page.height) * 100}%`, width: `${((searchArea.bbox[2] - searchArea.bbox[0]) / page.width) * 100}%`, height: `${((searchArea.bbox[3] - searchArea.bbox[1]) / page.height) * 100}%` }}>
              <span className="absolute -top-5 left-0 rounded bg-red-600 px-1.5 text-[11px] text-white">탐색 범위 — 이 안에서 찾지 못함</span>
            </div>
          )}
          {visible.map((region) => {
            const selected = selectedRegionIds.includes(region.id)
            const highlighted = highlightRegionIds.includes(region.id)
            const attach = highlighted && firstPulse
            if (attach) firstPulse = false
            return (
              <button
                key={region.id}
                ref={attach ? pulse : undefined}
                type="button"
                title={region.kind === 'control' ? `컨트롤 (${region.visual_features.control_type})` : `${region.text} · 신뢰도 ${region.confidence.toFixed(2)}`}
                aria-label={region.text || '체크박스'}
                aria-pressed={selected}
                className={`absolute border ${tone(region, selected, region.consent_block_id === selectedBlockId)} ${highlighted ? 'evidence-pulse z-10 border-2 border-red-600 bg-red-500/10' : ''}`}
                style={boxStyle(region, page.width, page.height)}
                onClick={(event) => { event.stopPropagation(); selectRegion(region.id, event.shiftKey) }}
              />
            )
          })}
        </div>
      </div>
    </section>
  )
}
