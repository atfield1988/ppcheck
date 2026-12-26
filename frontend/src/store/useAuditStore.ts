import { create } from 'zustand'
import { api, errorMessage } from '../api/client'
import { STATUS_LABEL } from '../components/StatusBadge'
import type { Analysis, Asset, ConsentBlock, ConsentInput, CorrectionChanges, CorrectionPatch, Evidence, Finding, FindingStatus, IsmsItem, IsmsUncheckedItem, IsmsUnmappedRule, Meta, Project, Region, Review, SemanticSlot, SlotType } from '../types/audit'

export type Tab = 'overview' | 'editor' | 'results' | 'html'

interface AuditState {
  meta: Meta | null
  projects: Project[]
  project: Project | null
  assets: Asset[]
  analysis: Analysis | null
  regions: Region[]
  blocks: ConsentBlock[]
  slots: SemanticSlot[]
  findings: Finding[]
  summary: IsmsItem[]
  unchecked: IsmsUncheckedItem[]
  uncheckedNote: string
  unmapped: IsmsUnmappedRule[]
  unmappedNote: string
  reviews: Review[]
  tab: Tab
  selectedBlockId: string | null
  selectedRegionIds: string[]
  highlightRegionIds: string[]
  searchArea: Evidence | null
  pageIndex: number
  busy: string | null
  error: string | null
  notice: string | null
  /** '읽은 글자가 맞음'을 누르거나 취소한 줄과 그래서 달라진 판정. 다른 일을 하면 지운다 */
  letterResult: { regionId: string; confirmed: boolean; changes: CorrectionChanges } | null
  /** 동의 수단 입력을 바꾼 동의와 그래서 달라진 판정. 다른 일을 하면 지운다 */
  inputResult: { blockId: string; changes: CorrectionChanges } | null

  setTab: (tab: Tab) => void
  setPage: (pageIndex: number) => void
  clearError: () => void
  clearNotice: () => void
  init: () => Promise<void>
  createProject: (body: Pick<Project, 'name' | 'service_name' | 'document_type' | 'age_group'>) => Promise<void>
  openProject: (project: Project) => Promise<void>
  deleteProject: (project: Project) => Promise<void>
  uploadFiles: (files: { file: File; input: ConsentInput }[]) => Promise<void>
  startAnalysis: () => Promise<void>
  refreshAnalysis: () => Promise<void>
  loadResults: () => Promise<void>
  selectBlock: (blockId: string | null) => void
  selectRegion: (regionId: string, additive: boolean) => void
  clearSelection: () => void
  saveCorrection: (regionId: string, patch: CorrectionPatch) => Promise<void>
  confirmLetters: (regionId: string, confirmed: boolean) => Promise<void>
  saveConsentInput: (blockId: string, input: ConsentInput | null) => Promise<void>
  tagSlot: (slotType: SlotType) => Promise<void>
  showEvidence: (evidence: Evidence[]) => void
  saveReview: (finding: Finding, expected: FindingStatus | null, note: string, clientReason: string) => Promise<void>
  removeReview: (review: Review) => Promise<void>
  downloadClientReport: (format: 'html' | 'csv', withNotChecked: boolean) => Promise<void>
}

const REPORT_ORDER: FindingStatus[] = ['violation', 'deficient', 'needs_review', 'conforming', 'not_applicable']

const emptyResults = { regions: [], blocks: [], slots: [], findings: [], summary: [], unchecked: [] as IsmsUncheckedItem[], uncheckedNote: '', unmapped: [] as IsmsUnmappedRule[], unmappedNote: '', reviews: [] as Review[], selectedBlockId: null, selectedRegionIds: [], highlightRegionIds: [], searchArea: null, pageIndex: 0 }

export const useAuditStore = create<AuditState>((set, get) => {
  const run = async (label: string, task: () => Promise<void>) => {
    set({ busy: label, error: null, notice: null, letterResult: null, inputResult: null })
    try {
      await task()
    } catch (error) {
      set({ error: errorMessage(error) })
    } finally {
      set({ busy: null })
    }
  }

  return {
    meta: null, projects: [], project: null, assets: [], analysis: null, ...emptyResults, tab: 'overview', busy: null, error: null, notice: null, letterResult: null, inputResult: null,

    setTab: (tab) => set({ tab }),
    setPage: (pageIndex) => set({ pageIndex }),
    clearError: () => set({ error: null }),
    clearNotice: () => set({ notice: null }),

    init: () => run('불러오는 중', async () => {
      const [meta, projects] = await Promise.all([api.meta(), api.listProjects()])
      set({ meta, projects })
    }),

    createProject: (body) => run('프로젝트 생성', async () => {
      const project = await api.createProject(body)
      set({ projects: [project, ...get().projects], project, assets: [], analysis: null, ...emptyResults })
    }),

    openProject: (project) => run('프로젝트 여는 중', async () => {
      const [assets, analyses] = await Promise.all([api.listAssets(project.id), api.listAnalyses(project.id)])
      set({ project, assets, analysis: analyses[0] ?? null, ...emptyResults })
      if (analyses[0] && (analyses[0].status === 'needs_review' || analyses[0].status === 'completed')) await get().loadResults()
    }),

    deleteProject: (project) => run('프로젝트 삭제', async () => {
      const remaining = (await api.deleteProject(project.id)).remaining_files ?? 0
      const current = get().project?.id === project.id
      set({ projects: get().projects.filter((item) => item.id !== project.id), notice: remaining ? `프로젝트를 삭제했지만 지우지 못한 파일 ${remaining}개가 남았습니다. 다른 프로그램에서 열려 있으면 닫아 주세요. 도구를 다시 시작하면 다시 지웁니다.` : null, ...(current ? { project: null, assets: [], analysis: null, ...emptyResults } : {}) })
    }),

    uploadFiles: (files) => run('업로드 중', async () => {
      const project = get().project
      if (!project) return
      let order = get().assets.reduce((max, asset) => Math.max(max, asset.sort_order + 1), 0)
      for (const { file, input } of files) {
        const asset = await api.uploadAsset(project.id, file, order++, input)
        set({ assets: [...get().assets, asset] })
      }
    }),

    startAnalysis: () => run('분석 요청', async () => {
      const { project, meta } = get()
      if (!project || !meta) return
      const analysis = await api.startAnalysis(project.id, meta)
      set({ analysis, ...emptyResults })
    }),

    refreshAnalysis: async () => {
      const current = get().analysis
      if (!current) return
      try {
        const analysis = await api.getAnalysis(current.id)
        if (get().analysis?.id !== analysis.id) return
        set({ analysis })
        if (analysis.status === 'needs_review' || analysis.status === 'completed') await get().loadResults()
      } catch (error) {
        set({ error: errorMessage(error) })
      }
    },

    loadResults: async () => {
      const analysis = get().analysis
      if (!analysis) return
      const [regions, blocks, slots, findings, summaryResponse, fresh, reviews] = await Promise.all([api.listRegions(analysis.id), api.listBlocks(analysis.id), api.listSlots(analysis.id), api.listFindings(analysis.id), api.summary(analysis.id), api.getAnalysis(analysis.id), api.listReviews(analysis.id)])
      if (get().analysis?.id !== analysis.id) return
      const selected = get().selectedBlockId
      set({ regions, blocks, slots, findings, summary: summaryResponse.items, unchecked: summaryResponse.isms_p_unchecked ?? [], uncheckedNote: summaryResponse.isms_p_unchecked_note ?? '', unmapped: summaryResponse.isms_p_unmapped_rules ?? [], unmappedNote: summaryResponse.isms_p_unmapped_note ?? '', reviews, analysis: fresh, selectedBlockId: blocks.some((block) => block.id === selected) ? selected : blocks.find((block) => !block.is_master)?.id ?? null })
    },

    selectBlock: (blockId) => set({ selectedBlockId: blockId, selectedRegionIds: [], highlightRegionIds: [], searchArea: null }),

    selectRegion: (regionId, additive) => {
      const region = get().regions.find((item) => item.id === regionId)
      const current = get().selectedRegionIds
      const next = additive ? (current.includes(regionId) ? current.filter((id) => id !== regionId) : [...current, regionId]) : [regionId]
      set({ selectedRegionIds: next, highlightRegionIds: [], searchArea: null, ...(region?.consent_block_id && !additive ? { selectedBlockId: region.consent_block_id } : {}) })
    },

    clearSelection: () => set({ selectedRegionIds: [], highlightRegionIds: [], searchArea: null }),

    saveCorrection: (regionId, patch) => run('수정 저장 및 재점검', async () => {
      const analysis = get().analysis
      if (!analysis) return
      await api.saveCorrection(analysis.id, regionId, patch)
      await get().loadResults()
    }),

    confirmLetters: (regionId, confirmed) => run(confirmed ? '글자 확인 및 재점검' : '글자 확인 취소 및 재점검', async () => {
      const analysis = get().analysis
      if (!analysis) return
      const { changes } = await api.saveCorrection(analysis.id, regionId, { text_confirmed: confirmed })
      await get().loadResults()
      set({ letterResult: { regionId, confirmed, changes } })
    }),

    saveConsentInput: (blockId, input) => run('동의 체크박스 입력 저장 및 재점검', async () => {
      const analysis = get().analysis
      if (!analysis) return
      const { changes } = await api.saveConsentInput(analysis.id, blockId, input)
      await get().loadResults()
      set({ inputResult: { blockId, changes } })
    }),

    tagSlot: (slotType) => run('슬롯 지정 및 재점검', async () => {
      const { analysis, selectedRegionIds, selectedBlockId } = get()
      if (!analysis || selectedRegionIds.length === 0) return
      await api.tagSlot(analysis.id, slotType, selectedRegionIds, selectedBlockId)
      await get().loadResults()
    }),

    saveReview: (finding, expected, note, clientReason) => run('판정 기록', async () => {
      const analysis = get().analysis
      if (!analysis) return
      const saved = await api.saveReview(analysis.id, { rule_id: finding.rule_id, consent_block_id: finding.consent_block_id, expected_status: expected, note, client_reason: clientReason })
      set({ reviews: [...get().reviews.filter((item) => item.id !== saved.id), saved] })
    }),

    removeReview: (review) => run('판정 삭제', async () => {
      const analysis = get().analysis
      if (!analysis) return
      await api.deleteReview(analysis.id, review.id)
      set({ reviews: get().reviews.filter((item) => item.id !== review.id) })
    }),

    downloadClientReport: (format, withNotChecked) => run('제출용 준비', async () => {
      const analysis = get().analysis
      if (!analysis) return
      const summary = await api.reviewSummary(analysis.id)
      const lines = []
      if (summary.pending > 0) {
        const parts = REPORT_ORDER.map((status) => `${STATUS_LABEL[status]} ${summary.pending_by_status[status] ?? 0}`)
        lines.push(`검수 전 도구 판정 ${summary.pending}건이 들어 있습니다(${parts.join(' · ')}). 제출용에 '검수 전'으로 표시됩니다.`)
      }
      if (summary.unmatched > 0) lines.push(`짝이 되는 판정이 없는 검수 판정 ${summary.unmatched}건은 제출용에 들어가지 않습니다.`)
      if (summary.reason_missing > 0) lines.push(`새로 지적한 판정 ${summary.reason_missing}건에 제출용 사유가 없습니다. 사유 없이 '컨설턴트 검토 결과 …으로 판정했습니다.'만 나갑니다.`)
      if (lines.length > 0 && !window.confirm(`${lines.join('\n')}\n\n그대로 내려받을까요?`)) return
      const link = document.createElement('a')
      link.href = api.reportUrl(analysis.id, format, 'client', withNotChecked)
      link.download = ''   // 파일 이름은 서버가 정한다
      link.click()
    }),

    showEvidence: (evidence) => {
      if (evidence.length === 0) return
      const regionIds = evidence.map((item) => item.region_id).filter((id): id is string => !!id)
      const first = get().regions.find((region) => region.id === regionIds[0])
      const area = evidence.find((item) => item.kind === 'search_area') ?? null
      set({ tab: 'editor', highlightRegionIds: regionIds, searchArea: area, selectedRegionIds: [], pageIndex: (first ?? evidence[0]).page_index, ...(first?.consent_block_id ? { selectedBlockId: first.consent_block_id } : {}) })
    },
  }
})
