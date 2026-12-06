import { useEffect, useState, type FormEvent } from 'react';
import { searchRecords } from './api';
import { type AuthUser, initializeAuth, login, logout } from './auth';
import { AdminPage } from './pages/AdminPage';
import { AiAssistantPage } from './pages/AiAssistantPage';
import { ChangesPage } from './pages/ChangesPage';
import { ChangeWorkspace } from './pages/ChangeWorkspace';
import { DashboardPage } from './pages/DashboardPage';
import { DocumentsPage } from './pages/DocumentsPage';
import { IntegrationsPage } from './pages/IntegrationsPage';
import { PartWorkspace } from './pages/PartWorkspace';
import { ProductsPage } from './pages/ProductsPage';
import { SearchPage } from './pages/SearchPage';

const navigation = [
  { label: '홈', path: '/' }, { label: '제품', path: '/products' },
  { label: '문서', path: '/documents' }, { label: '변경', path: '/changes' },
  { label: 'AI 도우미', path: '/ai' }, { label: '연계', path: '/integrations' },
  { label: '관리', path: '/admin' },
];

const BASE_PATH = (import.meta.env.BASE_URL ?? '/').replace(/\/$/, '');

function readRoute(): string {
  let pathname = window.location.pathname;
  if (BASE_PATH && pathname.startsWith(BASE_PATH)) {
    pathname = pathname.slice(BASE_PATH.length) || '/';
  }
  return `${pathname}${window.location.search}`;
}

function useRoute() {
  const [route, setRoute] = useState(readRoute);
  useEffect(() => {
    const update = () => setRoute(readRoute());
    window.addEventListener('popstate', update);
    return () => window.removeEventListener('popstate', update);
  }, []);
  const navigate = (target: string) => {
    const normalized = target.startsWith('/') ? target : `/${target}`;
    window.history.pushState({}, '', `${BASE_PATH}${normalized}`);
    setRoute(normalized);
    window.scrollTo({ top: 0 });
  };
  return { route, navigate };
}

function PlaceholderPage({ title }: { title: string }) {
  return <><div className="page-heading"><div><p className="eyebrow">WORKSPACE</p><h1>{title}</h1><p>우선순위 백로그에 따라 이 작업공간을 단계적으로 연결하고 있습니다.</p></div></div><section className="panel empty-work-mode"><strong>{title} 작업공간</strong><p>권한·검색·관계 컨텍스트를 유지하는 공통 셸은 준비되었습니다.</p></section></>;
}

export default function WorkspaceApp() {
  const { route, navigate } = useRoute();
  const [user, setUser] = useState<AuthUser | null | undefined>(undefined);
  const [authError, setAuthError] = useState<string | null>(null);
  const [globalQuery, setGlobalQuery] = useState('');
  const [suggestions, setSuggestions] = useState<Awaited<ReturnType<typeof searchRecords>>['items']>([]);
  const [searchFocused, setSearchFocused] = useState(false);
  useEffect(() => {
    initializeAuth()
      .then((authenticatedUser) => {
        setUser(authenticatedUser);
        window.dispatchEvent(new Event('popstate'));
      })
      .catch(() => {
        setAuthError('로그인 응답을 검증하지 못했습니다.');
        setUser(null);
      });
  }, []);
  useEffect(() => {
    if (globalQuery.trim().length < 2 || !user) { setSuggestions([]); return; }
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      searchRecords(globalQuery.trim(), controller.signal)
        .then((result) => setSuggestions(result.items.slice(0, 6)))
        .catch(() => setSuggestions([]));
    }, 220);
    return () => { window.clearTimeout(timer); controller.abort(); };
  }, [globalQuery, user]);
  if (user === undefined) return <main className="auth-screen"><div className="auth-card"><span className="brand__mark">AX</span><h1>AX-PLM</h1><p>인증 상태를 확인하는 중입니다.</p></div></main>;
  if (!user) return <main className="auth-screen"><div className="auth-card"><span className="brand__mark">AX</span><h1>AX-PLM</h1><p>제품 데이터에 접근하려면 사내 계정으로 로그인하세요.</p>{authError && <p className="auth-error">{authError}</p>}<button className="button button--primary" type="button" onClick={() => void login()}>Keycloak 로그인</button></div></main>;

  const pathname = route.split('?')[0];
  const detailMatch = pathname.match(/^\/products\/([^/]+)$/);
  const changeMatch = pathname.match(/^\/changes\/([^/]+)$/);
  const activePath = navigation.find((item) => item.path !== '/' && pathname.startsWith(item.path))?.path ?? '/';
  let page;
  if (detailMatch) page = <PartWorkspace partId={detailMatch[1]} navigate={navigate} />;
  else if (changeMatch) page = <ChangeWorkspace changeId={changeMatch[1]} navigate={navigate} />;
  else if (pathname === '/products') page = <ProductsPage key={route} navigate={navigate} />;
  else if (pathname === '/documents') page = <DocumentsPage />;
  else if (pathname === '/changes') page = <ChangesPage navigate={navigate} />;
  else if (pathname === '/search') { const params = new URLSearchParams(route.split('?')[1] ?? ''); page = <SearchPage key={route} query={params.get('q') ?? ''} filters={{ object_type: (params.get('object_type') as 'PartMaster' | 'Document' | null) ?? '', classification: params.get('classification') ?? '' }} navigate={navigate} />; }
  else if (pathname === '/integrations') page = <IntegrationsPage />;
  else if (pathname === '/ai') page = <AiAssistantPage navigate={navigate} />;
  else if (pathname === '/admin') page = <AdminPage />;
  else if (pathname === '/') page = <DashboardPage navigate={navigate} />;
  else page = <PlaceholderPage title={navigation.find((item) => item.path === activePath)?.label ?? '작업공간'} />;
  const submitSearch = (event: FormEvent) => { event.preventDefault(); if (globalQuery.trim().length >= 2) navigate(`/search?q=${encodeURIComponent(globalQuery.trim())}`); };
  return <div className="app-shell"><header className="topbar"><button className="brand brand-button" type="button" onClick={() => navigate('/')}><span className="brand__mark">AX</span><span>PLM</span></button><div className="global-search-wrap"><form className="global-search" onSubmit={submitSearch}><span aria-hidden="true">⌕</span><input aria-label="통합검색" value={globalQuery} onFocus={() => setSearchFocused(true)} onBlur={() => window.setTimeout(() => setSearchFocused(false), 150)} onChange={(event) => setGlobalQuery(event.target.value)} placeholder="품목번호, 명칭, 문서 검색" /><kbd>Enter</kbd></form>{searchFocused && suggestions.length > 0 && <div className="search-suggestions" role="listbox">{suggestions.map((item) => <button key={`${item.object_type}-${item.id}`} role="option" onMouseDown={() => { setGlobalQuery(item.number); setSuggestions([]); navigate(item.object_type === 'PartMaster' ? `/products/${item.id}` : `/search?q=${encodeURIComponent(item.number)}`); }}><span>{item.object_type === 'PartMaster' ? '품목' : '문서'}</span><strong>{item.number}</strong><small>{item.title}</small></button>)}</div>}</div><div className="context"><span>{user.siteIds[0] ?? (user.roles.includes('admin') ? '관리자 전사 보기' : '사업장 미지정')}</span><span className="context__divider">/</span><span>{user.projectIds[0] ?? '공통'}</span></div><button className="profile" type="button" title={`${user.name} · 로그아웃`} onClick={logout}>{user.name.slice(0, 2).toUpperCase()}</button></header><aside className="sidebar" aria-label="주 메뉴"><nav>{navigation.map((item) => <button key={item.path} className={activePath === item.path ? 'nav-item nav-item--active' : 'nav-item'} type="button" aria-current={activePath === item.path ? 'page' : undefined} onClick={() => navigate(item.path)}><span className="nav-item__icon" aria-hidden="true">{item.label.slice(0, 1)}</span>{item.label}</button>)}</nav><div className="system-status"><span className="system-status__dot" />API 연결 상태 확인</div></aside><main id="main-content" className="workspace">{page}</main></div>;
}
