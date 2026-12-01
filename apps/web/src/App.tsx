import { useEffect, useMemo, useState } from 'react';
import { getParts } from './api';
import { MetricCard } from './components/MetricCard';
import { StatusBadge, type StatusTone } from './components/StatusBadge';
import type { Part } from './types';

const navigation = ['홈', '제품', '문서', '변경', 'AI 도우미', '연계', '관리'];

const fallbackChanges = [
  { number: 'ECO-2026-0042', title: 'Main PCB 전원회로 변경', owner: '김설계', state: 'Approval' },
  { number: 'ECR-2026-0118', title: 'IC-201 단종 대응 요청', owner: '박구매', state: 'Review' },
  { number: 'ECN-2026-0039', title: '포장재 라벨 사양 배포', owner: '이품질', state: 'Published' },
];

function stateTone(state: string): StatusTone {
  if (state === 'Released' || state === 'Published') return 'success';
  if (state === 'Review' || state === 'Approval') return 'warning';
  if (state === 'InWork') return 'info';
  return 'neutral';
}

export default function App() {
  const [active, setActive] = useState('홈');
  const [parts, setParts] = useState<Part[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState('');

  useEffect(() => {
    const controller = new AbortController();
    getParts(controller.signal)
      .then((page) => setParts(page.items))
      .catch((reason: unknown) => {
        if (reason instanceof Error && reason.name !== 'AbortError') {
          setError('API에 연결할 수 없습니다. 백엔드 상태와 상관관계 ID를 확인하세요.');
        }
      })
      .finally(() => setLoading(false));
    return () => controller.abort();
  }, []);

  const visibleParts = useMemo(() => {
    const normalized = query.trim().toLowerCase();
    if (!normalized) return parts;
    return parts.filter(
      (part) =>
        part.part_number.toLowerCase().includes(normalized) ||
        part.name.toLowerCase().includes(normalized),
    );
  }, [parts, query]);

  return (
    <div className="app-shell">
      <header className="topbar">
        <a className="brand" href="#main-content" aria-label="AX-PLM 홈">
          <span className="brand__mark">AX</span>
          <span>PLM</span>
        </a>
        <label className="global-search">
          <span className="sr-only">통합검색</span>
          <span aria-hidden="true">⌕</span>
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="품목번호, 명칭, 문서 검색"
          />
          <kbd>Ctrl K</kbd>
        </label>
        <div className="context">
          <span>본사</span>
          <span className="context__divider">/</span>
          <span>AX-100</span>
        </div>
        <button className="profile" type="button" aria-label="사용자 메뉴">
          HK
        </button>
      </header>

      <aside className="sidebar" aria-label="주 메뉴">
        <nav>
          {navigation.map((item) => (
            <button
              key={item}
              className={active === item ? 'nav-item nav-item--active' : 'nav-item'}
              type="button"
              aria-current={active === item ? 'page' : undefined}
              onClick={() => setActive(item)}
            >
              <span className="nav-item__icon" aria-hidden="true">
                {item.slice(0, 1)}
              </span>
              {item}
            </button>
          ))}
        </nav>
        <div className="system-status">
          <span className="system-status__dot" aria-hidden="true" />
          모든 시스템 정상
        </div>
      </aside>

      <main id="main-content" className="workspace">
        <div className="page-heading">
          <div>
            <p className="eyebrow">2026년 9월 11일 · 본사 기준</p>
            <h1>제품 데이터 운영 현황</h1>
            <p>승인 대기와 변경 영향을 먼저 확인하세요.</p>
          </div>
          <button className="button button--primary" type="button">
            + 신규 품목
          </button>
        </div>

        <section className="metrics" aria-label="핵심 지표">
          <MetricCard label="내 승인 대기" value="7" detail="24시간 초과 2건" accent="amber" />
          <MetricCard label="진행 중 ECO" value="18" detail="이번 주 4건 릴리스" />
          <MetricCard label="데이터 품질" value="98.7%" detail="필수 속성 누락 13건" accent="green" />
          <MetricCard label="연계 대기" value="3" detail="재처리 필요 1건" accent="violet" />
        </section>

        {error && (
          <div className="alert" role="alert">
            <strong>연결 상태 확인</strong>
            <span>{error}</span>
          </div>
        )}

        <div className="content-grid">
          <section className="panel panel--wide" aria-labelledby="parts-title">
            <div className="panel__heading">
              <div>
                <p className="eyebrow">Product record</p>
                <h2 id="parts-title">최근 품목</h2>
              </div>
              <button className="button button--quiet" type="button">전체 보기</button>
            </div>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th scope="col">품목번호</th>
                    <th scope="col">품명</th>
                    <th scope="col">분류</th>
                    <th scope="col">상태</th>
                    <th scope="col">사업장</th>
                  </tr>
                </thead>
                <tbody>
                  {loading && (
                    <tr><td colSpan={5} className="table-state">품목을 불러오는 중입니다.</td></tr>
                  )}
                  {!loading && visibleParts.length === 0 && (
                    <tr>
                      <td colSpan={5} className="table-state">
                        {query ? '검색 조건에 맞는 품목이 없습니다.' : '등록된 품목이 없습니다.'}
                      </td>
                    </tr>
                  )}
                  {visibleParts.slice(0, 8).map((part) => (
                    <tr key={part.id}>
                      <td><button className="table-link" type="button">{part.part_number}</button></td>
                      <td>{part.name}</td>
                      <td>{part.classification}</td>
                      <td><StatusBadge label="InWork" tone={stateTone('InWork')} /></td>
                      <td>{part.site_id ?? '전사'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <aside className="panel ai-panel" aria-labelledby="ai-title">
            <div className="ai-panel__label">ON-PREMISE AI</div>
            <h2 id="ai-title">변경 영향 도우미</h2>
            <p>현재 권한 범위의 승인된 근거만 사용합니다.</p>
            <div className="ai-question">
              “IC-201 변경 시 영향을 받는 양산 BOM과 관련 도면을 찾아줘.”
            </div>
            <button className="button button--inverse" type="button">AI 도우미 열기</button>
            <p className="ai-panel__note">AI는 데이터를 변경하거나 승인하지 않습니다.</p>
          </aside>

          <section className="panel panel--wide" aria-labelledby="changes-title">
            <div className="panel__heading">
              <div>
                <p className="eyebrow">Engineering change</p>
                <h2 id="changes-title">최근 변경</h2>
              </div>
            </div>
            <ul className="change-list">
              {fallbackChanges.map((change) => (
                <li key={change.number}>
                  <div><strong>{change.number}</strong><span>{change.title}</span></div>
                  <span className="change-list__owner">{change.owner}</span>
                  <StatusBadge label={change.state} tone={stateTone(change.state)} />
                </li>
              ))}
            </ul>
          </section>

          <aside className="panel quick-panel" aria-labelledby="quick-title">
            <h2 id="quick-title">품질 알림</h2>
            <div className="quality-score"><strong>98.7</strong><span>/ 100</span></div>
            <div className="progress"><span style={{ width: '98.7%' }} /></div>
            <ul>
              <li><span>필수 속성 누락</span><strong>13</strong></li>
              <li><span>문서 체크섬 오류</span><strong>0</strong></li>
              <li><span>연계 미대사</span><strong>1</strong></li>
            </ul>
          </aside>
        </div>
      </main>
    </div>
  );
}
