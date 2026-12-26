import axios, { AxiosError } from 'axios'
import type { Analysis, Asset, ConsentBlock, ConsentInput, CorrectionChanges, CorrectionPatch, Finding, FindingStatus, HtmlArtifact, HtmlFieldPlan, HtmlTarget, IsmsSummary, Meta, Page, Project, Region, Review, ReviewSummary, SemanticSlot, SlotType } from '../types/audit'

const http = axios.create({ baseURL: '/api/v1' })

/** RFC 7807 응답에서 사람이 읽을 메시지를 뽑는다. */
export function errorMessage(error: unknown): string {
  if (error instanceof AxiosError) {
    const problem = error.response?.data as { title?: string; detail?: string; errors?: { field: string; message: string }[] } | undefined
    if (problem?.errors?.length) return problem.errors.map((item) => `${item.field}: ${item.message}`).join(', ')
    if (problem?.title) return problem.detail ? `${problem.title} — ${problem.detail}` : problem.title
    if (!error.response) return '백엔드에 연결할 수 없습니다. 서버(127.0.0.1:8000)가 켜져 있는지 확인하세요.'
    return `요청 실패 (${error.response.status})`
  }
  return error instanceof Error ? error.message : String(error)
}

async function allPages<T>(url: string, params: Record<string, string> = {}): Promise<T[]> {
  const items: T[] = []
  let cursor: string | null = null
  do {
    const response: { data: Page<T> } = await http.get<Page<T>>(url, { params: { ...params, limit: 500, ...(cursor ? { cursor } : {}) } })
    items.push(...response.data.data)
    cursor = response.data.pagination.has_more ? response.data.pagination.next_cursor : null
  } while (cursor)
  return items
}

export const api = {
  meta: async () => (await http.get<Meta>('/meta')).data,
  listProjects: () => allPages<Project>('/projects'),
  createProject: async (body: Pick<Project, 'name' | 'service_name' | 'document_type' | 'age_group'>) => (await http.post<Project>('/projects', body)).data,
  /** 지우지 못한 파일 수(모두 지웠으면 0) */
  deleteProject: async (projectId: string) => (await http.delete<{ remaining_files?: number } | ''>(`/projects/${projectId}`)).data || {},
  listAssets: async (projectId: string) => (await http.get<Asset[]>(`/projects/${projectId}/assets`)).data,
  uploadAsset: async (projectId: string, file: File, sortOrder: number, input: ConsentInput) => {
    const form = new FormData()
    form.append('file', file)
    form.append('sort_order', String(sortOrder))
    form.append('consent_control', input.consent_control)
    form.append('initial_state', input.initial_state)
    return (await http.post<Asset>(`/projects/${projectId}/assets`, form)).data
  },
  listAnalyses: async (projectId: string) => (await http.get<Analysis[]>(`/projects/${projectId}/analyses`)).data,
  startAnalysis: async (projectId: string, meta: Meta) => (await http.post<Analysis>(`/projects/${projectId}/analyses`, { rule_version: meta.rule_version, pattern_version: meta.pattern_version, threshold_version: meta.threshold_version, mapping_version: meta.mapping_version, stitch_images: true })).data,
  getAnalysis: async (analysisId: string) => (await http.get<Analysis>(`/analyses/${analysisId}`)).data,
  listRegions: (analysisId: string) => allPages<Region>(`/analyses/${analysisId}/regions`),
  listBlocks: async (analysisId: string) => (await http.get<ConsentBlock[]>(`/analyses/${analysisId}/consent-blocks`)).data,
  listSlots: async (analysisId: string) => (await http.get<SemanticSlot[]>(`/analyses/${analysisId}/slots`)).data,
  listFindings: (analysisId: string) => allPages<Finding>(`/analyses/${analysisId}/findings`),
  summary: async (analysisId: string) => (await http.get<IsmsSummary>(`/analyses/${analysisId}/isms-p-summary`)).data,
  saveCorrection: async (analysisId: string, regionId: string, patch: CorrectionPatch) => (await http.post<Analysis & { changes: CorrectionChanges }>(`/analyses/${analysisId}/corrections`, { region_id: regionId, patch, rerun_rules: true })).data,
  /** 동의 하나의 동의 수단 입력을 바꾸고 다시 평가한다. null 이면 캡처 입력을 다시 따른다 */
  saveConsentInput: async (analysisId: string, blockId: string, input: ConsentInput | null) => (await http.put<Analysis & { changes: CorrectionChanges }>(`/analyses/${analysisId}/consent-blocks/${blockId}/consent-input`, input ?? { consent_control: null })).data,
  tagSlot: async (analysisId: string, slotType: SlotType, regionIds: string[], blockId: string | null) => (await http.post<SemanticSlot>(`/analyses/${analysisId}/slots`, { slot_type: slotType, region_ids: regionIds, source: 'manual', consent_block_id: blockId })).data,
  htmlFields: async (analysisId: string, target: HtmlTarget) => (await http.get<HtmlFieldPlan>(`/analyses/${analysisId}/html-fields`, { params: target, paramsSerializer: { indexes: null } })).data,
  generateHtml: async (analysisId: string, body: { template_version: string; fields: Record<string, string> } & HtmlTarget) => (await http.post<HtmlArtifact>(`/analyses/${analysisId}/html`, body)).data,
  listReviews: async (analysisId: string) => (await http.get<Review[]>(`/analyses/${analysisId}/reviews`)).data,
  saveReview: async (analysisId: string, body: { rule_id: string; consent_block_id: string | null; expected_status: FindingStatus | null; note: string; client_reason: string }) => (await http.put<Review>(`/analyses/${analysisId}/reviews`, body)).data,
  deleteReview: async (analysisId: string, reviewId: string) => { await http.delete(`/analyses/${analysisId}/reviews/${reviewId}`) },
  reviewExportUrl: (analysisId: string) => `/api/v1/analyses/${analysisId}/reviews/export`,
  reviewSummary: async (analysisId: string) => (await http.get<ReviewSummary>(`/analyses/${analysisId}/review-summary`)).data,
  /** audience: internal 은 내부 검토용, client 는 제출용 */
  reportUrl: (analysisId: string, format: 'html' | 'csv', audience: 'internal' | 'client' = 'internal', withNotChecked = false) => `/api/v1/analyses/${analysisId}/report?format=${format}&audience=${audience}${withNotChecked ? '&include_not_checked=true' : ''}`,
  downloadText: async (url: string) => (await axios.get<string>(url, { responseType: 'text' })).data,
}
