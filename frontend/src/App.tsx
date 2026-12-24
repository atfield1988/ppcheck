import { useEffect } from 'react'
import { ShieldCheck, X } from 'lucide-react'
import { IsmsMatrixTable } from './components/audit/IsmsMatrixTable'
import { BlockInspectorList } from './components/editor/BlockInspectorList'
import { ImageOverlayCanvas } from './components/editor/ImageOverlayCanvas'
import { ProjectPanel } from './components/project/ProjectPanel'
import { HtmlRemediationPanel } from './components/remediation/HtmlRemediationPanel'
import { ANALYSIS_LABEL } from './components/StatusBadge'
import { useAuditStore, type Tab } from './store/useAuditStore'

const TABS: [Tab, string][] = [['overview', '프로젝트 개요'], ['editor', '검수 작업면'], ['results', 'ISMS-P 결과'], ['html', '양호 HTML']]
const POLL_MS = 1500

function App() {
  const { meta, project, analysis, tab, setTab, busy, error, clearError, notice, clearNotice, init, refreshAnalysis } = useAuditStore()

  useEffect(() => { void init() }, [init])

  // 분석이 끝날 때까지(검수 필요·완료·실패) 상태를 폴링한다. 언마운트·상태 변경 시 타이머를 해제한다.
  const status = analysis?.status
  const analysisId = analysis?.id
  useEffect(() => {
    if (status !== 'queued' && status !== 'running') return
    const timer = window.setInterval(() => { void refreshAnalysis() }, POLL_MS)
    return () => window.clearInterval(timer)
  }, [status, analysisId, refreshAnalysis])

  const ready = status === 'needs_review' || status === 'completed'

  return (
    <div className="flex min-h-screen">
      <aside className="flex w-56 shrink-0 flex-col border-r border-line bg-white print:hidden">
        <div className="flex items-center gap-2 border-b border-line px-4 py-4"><span className="flex h-8 w-8 items-center justify-center rounded-md bg-ink text-white"><ShieldCheck size={17} /></span><div><strong className="block leading-tight">Privacy</strong><small className="text-neutral-500">pattern auditor</small></div></div>
        <div className="border-b border-line px-4 py-3"><small className="block text-neutral-500">현재 프로젝트</small><strong className="block truncate">{project?.name ?? '선택 안 됨'}</strong>{analysis && <small className="text-neutral-600">{ANALYSIS_LABEL[analysis.status]}</small>}</div>
        <nav className="flex-1 p-2">
          {TABS.map(([key, label], index) => (
            <button key={key} disabled={key !== 'overview' && !ready} className={`mb-1 flex w-full items-center gap-2 rounded-md px-3 py-2 text-left disabled:cursor-not-allowed disabled:text-neutral-400 ${tab === key ? 'bg-ink text-white' : 'hover:bg-neutral-100'}`} onClick={() => setTab(key)}>
              <span className="font-mono text-xs opacity-70">0{index + 1}</span>{label}
            </button>
          ))}
        </nav>
        <div className="border-t border-line px-4 py-3 text-xs text-neutral-500">
          <div className="flex items-center gap-1.5"><span className={`h-2 w-2 rounded-full ${meta ? 'bg-emerald-500' : 'bg-red-500'}`} />{meta ? '패턴 엔진 연결됨 · 로컬 처리' : '백엔드 연결 안 됨'}</div>
          {meta && <div className="mt-1 font-mono">rule {meta.rule_version} · pattern {meta.pattern_version}<br />threshold {meta.threshold_version} · mapping {meta.mapping_version}</div>}
        </div>
      </aside>

      <main className="min-w-0 flex-1 p-5">
        <header className="mb-4 flex items-end justify-between gap-4 print:hidden">
          <div><p className="kicker">Internal review console · 생성형 AI 미사용 · 외부 전송 없음</p><h1 className="text-xl font-semibold">{TABS.find(([key]) => key === tab)?.[1]}</h1></div>
          {busy && <span className="chip border-blue-200 bg-blue-50 text-blue-700">{busy}…</span>}
        </header>
        {error && <div role="alert" className="mb-4 flex items-start gap-2 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-red-800 print:hidden"><span className="flex-1">{error}</span><button aria-label="오류 닫기" onClick={clearError}><X size={15} /></button></div>}
        {notice && <div role="status" className="mb-4 flex items-start gap-2 rounded-md border border-amber-300 bg-amber-50 px-3 py-2 text-amber-900 print:hidden"><span className="flex-1">{notice}</span><button aria-label="안내 닫기" onClick={clearNotice}><X size={15} /></button></div>}

        {tab === 'overview' && <ProjectPanel />}
        {tab === 'editor' && <div className="grid h-[calc(100vh-110px)] gap-4 xl:grid-cols-2"><ImageOverlayCanvas /><BlockInspectorList /></div>}
        {tab === 'results' && <IsmsMatrixTable />}
        {tab === 'html' && <HtmlRemediationPanel />}
      </main>
    </div>
  )
}

export default App
