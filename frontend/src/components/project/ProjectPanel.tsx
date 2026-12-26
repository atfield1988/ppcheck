import { useRef, useState } from 'react'
import { FolderOpen, Play, Plus, Trash2, Upload } from 'lucide-react'
import { useAuditStore } from '../../store/useAuditStore'
import type { Asset, ConsentInput, DocumentType, Project } from '../../types/audit'
import { ConsentInputFields, NO_INPUT, inputLabel } from '../ConsentInputFields'
import { ANALYSIS_LABEL, STATUS_LABEL } from '../StatusBadge'

const DOCUMENT_TYPES: [DocumentType, string][] = [['auto', '자동 판별'], ['collection_use', '수집·이용'], ['third_party', '제3자 제공'], ['marketing', '마케팅·광고'], ['sensitive', '민감·고유식별'], ['child', '아동'], ['notice', '안내·고지'], ['overseas', '국외 이전'], ['consignment', '처리 위탁']]

/** 올린 캡처의 동의 체크박스 입력. 예전에 올린 캡처는 그때 고른 '캡처 상태'를 함께 보인다 */
const captureLabel = (asset: Asset) => {
  const old = asset.capture_state === 'initial' ? ' · 최초 진입 화면' : asset.capture_state === 'after_interaction' ? ' · 조작 후 화면' : ''
  return `동의 체크박스 ${inputLabel(asset)}${old}`
}

const deleteQuestion = (name: string) => `'${name}' 프로젝트와 업로드한 이미지·생성 HTML을 모두 삭제합니다.

예전 DB 백업에는 내용이 남을 수 있습니다. 백업까지 지우려면 도구를 끈 뒤 저장소 폴더에서 아래 명령을 실행하세요(먼저 목록을 보이고 확인을 받습니다).
.venv\\Scripts\\python scripts\\clean_storage.py --delete-backups`

const REANALYSE_QUESTION = `다시 분석하면 새 분석이 만들어집니다. 지금 분석의 검수 판정과 수정이 새 분석으로 옮겨지지 않습니다. 동의마다 바꾼 체크박스 입력도 옮겨지지 않습니다.

필요하면 먼저 보고서와 검수 판정을 내려받으세요. 다시 분석할까요?`

export function ProjectPanel() {
  const { meta, projects, project, assets, analysis, busy, createProject, openProject, deleteProject, uploadFiles, startAnalysis, setTab } = useAuditStore()
  const [form, setForm] = useState<Pick<Project, 'name' | 'service_name' | 'document_type' | 'age_group'>>({ name: '', service_name: '', document_type: 'auto', age_group: 'unknown' })
  const input = useRef<HTMLInputElement>(null)
  const [pending, setPending] = useState<{ file: File; input: ConsentInput }[]>([])
  const [common, setCommon] = useState<ConsentInput>(NO_INPUT)
  const running = analysis?.status === 'queued' || analysis?.status === 'running'
  const finished = analysis?.status === 'needs_review' || analysis?.status === 'completed'

  const accept = (list: FileList | null) => {
    const files = Array.from(list ?? []).filter((file) => file.type === 'image/png' || file.type === 'image/jpeg')
    if (files.length) setPending((prev) => [...prev, ...files.map((file) => ({ file, input: common }))])
  }
  const upload = () => { const items = pending; setPending([]); void uploadFiles(items) }

  return (
    <div className="grid gap-4 lg:grid-cols-[340px_1fr]">
      <section className="panel">
        <div className="panel-head"><div><p className="kicker">01 / Project</p><h3 className="font-semibold">프로젝트</h3></div></div>
        <form className="space-y-2 border-b border-line p-4" onSubmit={(event) => { event.preventDefault(); if (form.name.trim()) void createProject({ ...form, name: form.name.trim() }).then(() => setForm({ ...form, name: '', service_name: '' })) }}>
          <input className="field" placeholder="프로젝트 이름 (예: 커머스 회원가입)" value={form.name} maxLength={200} onChange={(event) => setForm({ ...form, name: event.target.value })} />
          <input className="field" placeholder="서비스 이름" value={form.service_name} maxLength={200} onChange={(event) => setForm({ ...form, service_name: event.target.value })} />
          <div className="grid grid-cols-2 gap-2">
            <select className="field" value={form.document_type} onChange={(event) => setForm({ ...form, document_type: event.target.value as DocumentType })} aria-label="문서 유형">
              {DOCUMENT_TYPES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
            <select className="field" value={form.age_group} onChange={(event) => setForm({ ...form, age_group: event.target.value as Project['age_group'] })} aria-label="이용자 연령">
              <option value="unknown">연령 미확인</option><option value="adult">성인만</option><option value="includes_under_14">만 14세 미만 포함</option>
            </select>
          </div>
          <button className="btn-primary w-full justify-center" disabled={!form.name.trim() || busy !== null}><Plus size={15} />새 프로젝트</button>
        </form>
        <ul className="max-h-[420px] divide-y divide-line overflow-auto">
          {projects.length === 0 && <li className="p-4 text-neutral-500">프로젝트가 없습니다. 위에서 만들어 주세요.</li>}
          {projects.map((item) => (
            <li key={item.id} className={`flex items-center gap-2 px-4 py-2.5 ${project?.id === item.id ? 'bg-blue-50' : ''}`}>
              <button className="flex min-w-0 flex-1 items-center gap-2 text-left" onClick={() => void openProject(item)}>
                <FolderOpen size={15} className="shrink-0 text-neutral-500" />
                <span className="min-w-0"><span className="block truncate font-medium">{item.name}</span><span className="block truncate text-xs text-neutral-500">{item.service_name || '서비스명 없음'} · {new Date(item.created_at).toLocaleDateString('ko-KR')}</span></span>
              </button>
              <button className="rounded p-1 text-neutral-400 hover:bg-red-50 hover:text-red-600" title="프로젝트와 업로드 이미지 삭제" onClick={() => { if (window.confirm(deleteQuestion(item.name))) void deleteProject(item) }}><Trash2 size={15} /></button>
            </li>
          ))}
        </ul>
      </section>

      <section className="panel">
        <div className="panel-head">
          <div><p className="kicker">02 / Capture input</p><h3 className="font-semibold">{project ? project.name : '프로젝트를 선택하세요'}</h3></div>
          {project && <button className="btn-primary" disabled={assets.length === 0 || running || busy !== null} onClick={() => { if (!finished || window.confirm(REANALYSE_QUESTION)) void startAnalysis() }}><Play size={15} />{finished ? '다시 분석' : '분석 시작'}</button>}
        </div>
        {project && (
          <div className="space-y-4 p-4">
            <div className="flex cursor-pointer flex-col items-center gap-2 rounded-lg border-2 border-dashed border-line bg-paper px-4 py-8 text-center hover:border-accent" onClick={() => input.current?.click()} onDragOver={(event) => event.preventDefault()} onDrop={(event) => { event.preventDefault(); accept(event.dataTransfer.files) }}>
              <Upload size={22} className="text-neutral-500" />
              <strong>동의 화면 캡처를 놓거나 눌러서 선택하세요</strong>
              <span className="text-xs text-neutral-500">PNG · JPG / 여러 장 가능(위에서 아래 순서로 이어 붙여 분석) / 파일당 20MB 이하</span>
              <span className="text-xs text-neutral-700">원본 PNG 캡처를 그대로 올리세요. 메신저로 받은 이미지, JPG로 다시 저장하거나 크기를 줄인 이미지는 판정이 달라질 수 있습니다.</span>
              <input ref={input} type="file" accept="image/png,image/jpeg" multiple hidden onChange={(event) => { accept(event.target.files); event.target.value = '' }} />
            </div>
            <div className="space-y-2 rounded-md border border-line p-3">
              <div className="flex flex-wrap items-center gap-2">
                <strong className="text-xs">동의 체크박스</strong>
                <ConsentInputFields value={common} onChange={(value) => setCommon(value ?? NO_INPUT)} label="모든 장" />
                <button type="button" className="btn" disabled={pending.length === 0} onClick={() => setPending((prev) => prev.map((item) => ({ ...item, input: common })))}>모든 장에 적용</button>
              </div>
              <ul className="list-disc space-y-0.5 pl-4 text-xs text-neutral-500">
                <li>이 캡처의 동의를 받는 체크박스가 서비스에 있는지 고르세요. 목록 화면처럼 다른 화면에 있어도 '있음'입니다. '없음'이면 미흡으로 판정합니다.</li>
                <li>처음 상태 '켜짐'은 이 캡처의 동의 모두를 위반으로 판정합니다. 동의마다 다르면 '화면에 보이는 그대로'를 고르거나, 분석한 뒤 동의마다 바꾸세요.</li>
                <li>'모름'으로 두면 화면에서 찾아 판정하고, 찾지 못하면 확인필요입니다.</li>
              </ul>
              {pending.length > 0 && (
                <>
                  <ul className="space-y-1">
                    {pending.map((item, index) => (
                      <li key={`${item.file.name}-${index}`} className="flex flex-wrap items-center gap-2 text-xs">
                        <span className="min-w-0 flex-1 truncate">{item.file.name}</span>
                        <ConsentInputFields value={item.input} onChange={(value) => setPending((prev) => prev.map((entry, i) => (i === index ? { ...entry, input: value ?? NO_INPUT } : entry)))} label={item.file.name} />
                        <button type="button" className="btn" onClick={() => setPending((prev) => prev.filter((_, i) => i !== index))}>제외</button>
                      </li>
                    ))}
                  </ul>
                  <button className="btn-primary" disabled={busy !== null} onClick={upload}><Upload size={15} />{pending.length}장 업로드</button>
                </>
              )}
            </div>
            {assets.length > 0 && (
              <ul className="grid grid-cols-2 gap-3 md:grid-cols-4">
                {assets.map((asset) => (
                  <li key={asset.id} className="overflow-hidden rounded-md border border-line">
                    <img src={asset.url} alt={asset.filename} className="h-36 w-full bg-neutral-100 object-cover object-top" />
                    <div className="px-2 py-1.5 text-xs"><span className="block truncate font-medium">{asset.sort_order + 1}. {asset.filename}</span><span className="text-neutral-500">{asset.width} × {asset.height}px</span><span className="mt-0.5 block text-neutral-600">{captureLabel(asset)}</span></div>
                  </li>
                ))}
              </ul>
            )}
            {analysis && (
              <div className="rounded-md border border-line p-3">
                <div className="flex flex-wrap items-center gap-2">
                  <strong>분석 상태: {ANALYSIS_LABEL[analysis.status]}</strong>
                  {running && <span className="h-2 w-2 animate-ping rounded-full bg-accent" />}
                  {finished && <button className="btn ml-auto" onClick={() => setTab('editor')}>검수 작업면 열기</button>}
                </div>
                {(analysis.notices ?? []).map((notice) => <p key={`${notice.code}-${notice.page_index}`} className="mt-2 rounded border border-amber-200 bg-amber-50 px-2 py-1 text-xs text-amber-900">{notice.page_index === null ? '' : `${notice.page_index + 1}장: `}{notice.message}</p>)}
                {analysis.status === 'failed' && <p className="mt-2 text-red-700">분석에 실패했습니다 (오류 코드: {analysis.error_code}). {analysis.error_code === 'OcrModelMissingError' ? 'OCR 모델 파일이 없습니다. `python scripts/fetch_ocr_models.py`를 실행하세요.' : analysis.error_code === 'asset_hash_mismatch' ? '저장된 캡처 파일이 업로드한 때와 다릅니다. 새 프로젝트를 만들어 캡처를 다시 올려 주세요.' : '백엔드 로그를 확인하세요.'}</p>}
                {finished && <p className="mt-3 text-xs text-neutral-500">도구 판정 기준입니다. 검수 판정은 반영하지 않았습니다.</p>}
                {finished && (
                  <>
                  <dl className="mt-1 grid grid-cols-5 gap-2 text-center">
                    {(meta?.status_priority ?? []).map((status) => <div key={status} className="rounded border border-line py-2"><dt className="text-xs text-neutral-500">{STATUS_LABEL[status]}</dt><dd className="text-lg font-semibold">{analysis.finding_counts[status] ?? 0}</dd></div>)}
                  </dl>
                  {analysis.finding_counts.not_checked > 0 && <p className="mt-1 text-xs text-neutral-500" data-testid="not-checked-count">점검 안 함 {analysis.finding_counts.not_checked}건은 위 건수에 넣지 않았습니다. 적합하다는 뜻이 아닙니다.</p>}
                  </>
                )}
                {analysis.result_hash && <p className="mt-2 break-all font-mono text-[11px] text-neutral-500">result_hash {analysis.result_hash} · OCR {analysis.ocr_model_version} · mapping {analysis.mapping_version ?? '기록 없음'}</p>}
              </div>
            )}
          </div>
        )}
      </section>
    </div>
  )
}
