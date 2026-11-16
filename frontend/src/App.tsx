import { useState, type ReactNode } from 'react'
import { ArrowUpRight, Check, ChevronRight, FileImage, Flag, FolderOpen, Info, Layers3, ScanLine, ShieldCheck, Upload, WandSparkles } from 'lucide-react'

type Finding = { id: string; label: string; code: string; status: '미흡' | '확인필요' | '양호'; detail: string }
type Block = { id: string; title: string; type: string; status: string; regions: number }

const demoBlocks: Block[] = [
  { id: 'CB-001', title: '개인정보 수집·이용 동의', type: '필수', status: '검수 대기', regions: 14 },
  { id: 'CB-002', title: '개인정보 제3자 제공 동의', type: '필수', status: '미흡 2건', regions: 9 },
  { id: 'CB-003', title: '마케팅·광고성 정보 수신', type: '선택', status: '확인필요', regions: 6 },
]

const findings: Finding[] = [
  { id: 'F-01', code: 'CMN-02-02', label: '선택 동의 거부권', status: '미흡', detail: '선택 동의 블록에서 거부권 문구를 찾지 못했습니다.' },
  { id: 'F-02', code: 'C3-02', label: '제공받는 자의 구체성', status: '확인필요', detail: '“제휴사 등” 표현이 발견되어 실제 제공처 확인이 필요합니다.' },
  { id: 'F-03', code: 'CMN-04-01', label: '중요 내용 강조', status: '양호', detail: '보유기간 영역에 글자 크기 1.24배와 색상 강조가 측정되었습니다.' },
]

function Badge({ children, tone = 'neutral' }: { children: ReactNode; tone?: 'neutral' | 'danger' | 'warn' | 'good' }) {
  return <span className={`badge ${tone}`}>{children}</span>
}

function App() {
  const [active, setActive] = useState('검수 작업면')
  const [selected, setSelected] = useState('CB-002')
  const [uploaded, setUploaded] = useState(false)

  return <div className="app-shell">
    <aside className="rail">
      <div className="wordmark"><span className="mark">P</span><div><strong>Privacy</strong><small>pattern auditor</small></div></div>
      <div className="project-chip"><FolderOpen size={16}/><div><small>현재 프로젝트</small><strong>커머스 회원가입</strong></div><ChevronRight size={15}/></div>
      <nav className="nav">
        {['프로젝트 개요', '검수 작업면', 'ISMS-P 결과', '양호 HTML'].map((item, index) => <button className={active === item ? 'nav-item active' : 'nav-item'} onClick={() => setActive(item)} key={item}><span className="nav-index">0{index + 1}</span>{item}</button>)}
      </nav>
      <div className="rail-bottom"><div className="version"><span className="dot"/>패턴 엔진 정상</div><small>rule 1.1.0 · pattern 1.0.1</small></div>
    </aside>
    <main className="main">
      <header className="topbar"><div><p className="eyebrow">INTERNAL REVIEW CONSOLE / 2026.11.16</p><h1>{active}</h1></div><div className="top-actions"><span className="offline"><span className="dot"/>로컬 처리</span><button className="icon-button"><Info size={17}/></button><button className="avatar">심</button></div></header>
      <section className="intro"><div><h2>근거가 보이는 동의문 점검</h2><p>생성형 AI 없이 OCR 좌표, 픽셀 패턴, 정규식 규칙으로 화면을 계측합니다.</p></div><div className="intro-meta"><span>THRESHOLD 1.0.0</span><span>SQLite / BackgroundTasks</span></div></section>
      <section className="metrics"><div className="metric"><span>분석 상태</span><strong>{uploaded ? '검수 대기' : '분석 준비'}</strong><small>{uploaded ? 'ConsentBlock 3개 생성' : '이미지를 업로드하세요'}</small></div><div className="metric"><span>미흡</span><strong className="red">{uploaded ? '2' : '—'}</strong><small>규칙 근거 있음</small></div><div className="metric"><span>확인필요</span><strong className="amber">{uploaded ? '4' : '—'}</strong><small>현장 증적 확인</small></div><div className="metric"><span>처리 방식</span><strong>Pattern-only</strong><small>외부 전송 없음</small></div></section>
      <div className="workspace">
        <section className="panel source-panel"><div className="panel-head"><div><span className="section-kicker">01 / CAPTURE INPUT</span><h3>화면 캡처</h3></div><button className="text-button"><FileImage size={15}/> 원본 보기</button></div><div className={`dropzone ${uploaded ? 'uploaded' : ''}`} onClick={() => setUploaded(true)}><div className="drop-icon"><Upload size={20}/></div><strong>{uploaded ? 'capture_01.png · 분석 완료' : '캡처 이미지를 놓으세요'}</strong><span>{uploaded ? '1920 × 4120 px · SHA-256 보관됨' : 'PNG, JPG / 여러 장 업로드 가능'}</span><button className="upload-button"><ScanLine size={16}/>{uploaded ? '다시 분석' : '파일 선택'}</button></div><div className="image-preview"><div className="fake-screen"><div className="fake-status">09:41　　회원가입</div><div className="fake-title">개인정보 수집·이용 동의</div><div className="fake-rule"/><div className="fake-row"><b>수집 목적</b><span>회원 서비스 제공 및 본인 확인</span></div><div className="fake-row highlight"><b>보유·이용 기간</b><span>회원 탈퇴 시까지</span></div><div className="fake-row"><b>수집 항목</b><span>이름, 이메일, 휴대전화번호</span></div><div className="fake-check">□　필수 동의합니다</div><div className="fake-check muted">□　선택 마케팅 정보 수신</div></div><div className="bbox b1">목적</div><div className="bbox b2">보유기간</div><div className="measure">font 1.24×<br/>color Δ 78</div></div></section>
        <section className="panel review-panel"><div className="panel-head"><div><span className="section-kicker">02 / CONSENT BLOCKS</span><h3>동의 블록 검수</h3></div><Badge tone="warn">검수 1건 필요</Badge></div><div className="block-list">{demoBlocks.map(block => <button className={`block-row ${selected === block.id ? 'selected' : ''}`} onClick={() => setSelected(block.id)} key={block.id}><div className="block-num">{block.id.slice(-2)}</div><div className="block-copy"><strong>{block.title}</strong><span>{block.type} · {block.regions}개 영역</span></div><Badge tone={block.status.includes('미흡') ? 'danger' : block.status.includes('확인') ? 'warn' : 'neutral'}>{block.status}</Badge><ChevronRight size={16}/></button>)}</div><div className="slot-card"><div className="slot-title"><Layers3 size={16}/><strong>{selected} / 슬롯 태깅</strong><span>자동 탐지 + 수동 보정</span></div><div className="slot-grid"><span className="slot active">목적</span><span className="slot active">항목</span><span className="slot active">보유기간</span><span className="slot">제공받는 자</span><span className="slot">거부권</span><span className="slot">법적 근거</span></div><button className="outline-button"><Flag size={15}/> 선택 영역을 슬롯으로 지정</button></div></section>
      </div>
      <section className="panel findings-panel"><div className="panel-head"><div><span className="section-kicker">03 / EVIDENCE LEDGER</span><h3>점검 근거</h3></div><button className="outline-button">ISMS-P 요약 <ArrowUpRight size={15}/></button></div><div className="finding-list">{findings.map(item => <div className="finding-row" key={item.id}><div className={`finding-icon ${item.status === '미흡' ? 'danger' : item.status === '확인필요' ? 'warn' : 'good'}`}>{item.status === '양호' ? <Check size={15}/> : <Flag size={15}/>}</div><div className="finding-main"><div><strong>{item.label}</strong><span className="rule-code">{item.code}</span></div><p>{item.detail}</p></div><Badge tone={item.status === '미흡' ? 'danger' : item.status === '확인필요' ? 'warn' : 'good'}>{item.status}</Badge><button className="more">보기</button></div>)}</div></section>
      <section className="next-step"><div className="next-icon"><WandSparkles size={19}/></div><div><strong>다음 단계: 양호 HTML 재구성</strong><p>누락 슬롯은 임의 생성하지 않고 입력 필요 플레이스홀더로 남깁니다.</p></div><button className="primary-button" onClick={() => setActive('양호 HTML')}>재구성 화면 열기 <ArrowUpRight size={16}/></button></section>
    </main>
  </div>
}

export default App
