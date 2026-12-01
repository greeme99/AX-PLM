export interface AuthUser {
  sub: string;
  name: string;
  roles: string[];
  siteIds: string[];
  projectIds: string[];
}

interface TokenResponse {
  access_token: string;
  refresh_token?: string;
  expires_in: number;
}

interface JwtClaims {
  sub: string;
  name?: string;
  preferred_username?: string;
  exp: number;
  realm_access?: { roles?: string[] };
  site_ids?: string[];
  project_ids?: string[];
}

const AUTH_MODE = import.meta.env.VITE_AUTH_MODE ?? 'development';
const KEYCLOAK_URL = import.meta.env.VITE_KEYCLOAK_URL ?? 'http://localhost:8081';
const REALM = import.meta.env.VITE_KEYCLOAK_REALM ?? 'ax-enterprise';
const CLIENT_ID = import.meta.env.VITE_KEYCLOAK_CLIENT_ID ?? 'ax-plm-web';
const TOKEN_KEY = 'axplm.access_token';
const REFRESH_KEY = 'axplm.refresh_token';
const VERIFIER_KEY = 'axplm.pkce_verifier';
const STATE_KEY = 'axplm.oidc_state';

function oidcEndpoint(path: string): string {
  return `${KEYCLOAK_URL}/realms/${REALM}/protocol/openid-connect/${path}`;
}

function redirectUri(): string {
  return `${window.location.origin}/auth/callback`;
}

function base64Url(bytes: Uint8Array): string {
  let binary = '';
  bytes.forEach((byte) => (binary += String.fromCharCode(byte)));
  return btoa(binary).replaceAll('+', '-').replaceAll('/', '_').replaceAll('=', '');
}

function randomValue(length = 48): string {
  return base64Url(crypto.getRandomValues(new Uint8Array(length)));
}

async function challenge(verifier: string): Promise<string> {
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(verifier));
  return base64Url(new Uint8Array(digest));
}

function decodeToken(token: string): JwtClaims {
  const encoded = token.split('.')[1];
  if (!encoded) throw new Error('Invalid access token');
  const base64 = encoded.replaceAll('-', '+').replaceAll('_', '/');
  const normalized = base64.padEnd(Math.ceil(base64.length / 4) * 4, '=');
  return JSON.parse(atob(normalized)) as JwtClaims;
}

function userFromToken(token: string): AuthUser {
  const claims = decodeToken(token);
  return {
    sub: claims.sub,
    name: claims.name ?? claims.preferred_username ?? claims.sub,
    roles: claims.realm_access?.roles ?? [],
    siteIds: claims.site_ids ?? [],
    projectIds: claims.project_ids ?? [],
  };
}

async function exchangeToken(parameters: URLSearchParams): Promise<TokenResponse> {
  const response = await fetch(oidcEndpoint('token'), {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: parameters,
  });
  if (!response.ok) throw new Error('OIDC token exchange failed');
  return response.json() as Promise<TokenResponse>;
}

function storeTokens(tokens: TokenResponse): AuthUser {
  sessionStorage.setItem(TOKEN_KEY, tokens.access_token);
  if (tokens.refresh_token) sessionStorage.setItem(REFRESH_KEY, tokens.refresh_token);
  return userFromToken(tokens.access_token);
}

async function refreshSession(refreshToken: string): Promise<AuthUser | null> {
  try {
    const tokens = await exchangeToken(
      new URLSearchParams({
        grant_type: 'refresh_token',
        client_id: CLIENT_ID,
        refresh_token: refreshToken,
      }),
    );
    return storeTokens(tokens);
  } catch {
    clearSession();
    return null;
  }
}

export function isOidcMode(): boolean {
  return AUTH_MODE === 'oidc';
}

export async function initializeAuth(): Promise<AuthUser | null> {
  if (!isOidcMode()) {
    return { sub: 'web-developer', name: '개발 관리자', roles: ['admin'], siteIds: [], projectIds: [] };
  }
  const url = new URL(window.location.href);
  const code = url.searchParams.get('code');
  if (url.pathname === '/auth/callback' && code) {
    const returnedState = url.searchParams.get('state');
    const expectedState = sessionStorage.getItem(STATE_KEY);
    const verifier = sessionStorage.getItem(VERIFIER_KEY);
    if (!verifier || !expectedState || returnedState !== expectedState) {
      clearSession();
      throw new Error('OIDC state validation failed');
    }
    const tokens = await exchangeToken(
      new URLSearchParams({
        grant_type: 'authorization_code',
        client_id: CLIENT_ID,
        code,
        redirect_uri: redirectUri(),
        code_verifier: verifier,
      }),
    );
    sessionStorage.removeItem(STATE_KEY);
    sessionStorage.removeItem(VERIFIER_KEY);
    const user = storeTokens(tokens);
    window.history.replaceState({}, '', '/');
    return user;
  }
  const accessToken = sessionStorage.getItem(TOKEN_KEY);
  if (!accessToken) return null;
  const claims = decodeToken(accessToken);
  if (claims.exp * 1000 > Date.now() + 60_000) return userFromToken(accessToken);
  const refreshToken = sessionStorage.getItem(REFRESH_KEY);
  return refreshToken ? refreshSession(refreshToken) : null;
}

export async function login(): Promise<void> {
  const verifier = randomValue();
  const state = randomValue(24);
  sessionStorage.setItem(VERIFIER_KEY, verifier);
  sessionStorage.setItem(STATE_KEY, state);
  const parameters = new URLSearchParams({
    client_id: CLIENT_ID,
    redirect_uri: redirectUri(),
    response_type: 'code',
    scope: 'openid email profile ax-claims',
    state,
    code_challenge: await challenge(verifier),
    code_challenge_method: 'S256',
  });
  window.location.assign(`${oidcEndpoint('auth')}?${parameters}`);
}

export function clearSession(): void {
  sessionStorage.removeItem(TOKEN_KEY);
  sessionStorage.removeItem(REFRESH_KEY);
  sessionStorage.removeItem(STATE_KEY);
  sessionStorage.removeItem(VERIFIER_KEY);
}

export function logout(): void {
  clearSession();
  if (isOidcMode()) {
    const parameters = new URLSearchParams({ client_id: CLIENT_ID, post_logout_redirect_uri: window.location.origin });
    window.location.assign(`${oidcEndpoint('logout')}?${parameters}`);
  } else {
    window.location.reload();
  }
}

export function authHeaders(): Record<string, string> {
  if (!isOidcMode()) return { 'X-User-ID': 'web-developer', 'X-Roles': 'admin' };
  const token = sessionStorage.getItem(TOKEN_KEY);
  return token ? { Authorization: `Bearer ${token}` } : {};
}
