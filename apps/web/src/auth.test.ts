import { afterEach, describe, expect, it, vi } from 'vitest';

function tokenWithClaims(claims: Record<string, unknown>): string {
  const payload = btoa(JSON.stringify(claims)).replaceAll('+', '-').replaceAll('/', '_').replaceAll('=', '');
  return `eyJhbGciOiJub25lIn0.${payload}.test`;
}

async function loadOidcAuth() {
  vi.stubEnv('VITE_AUTH_MODE', 'oidc');
  vi.stubEnv('VITE_KEYCLOAK_URL', 'http://localhost:8081');
  vi.resetModules();
  return import('./auth');
}

afterEach(() => {
  sessionStorage.clear();
  window.history.replaceState({}, '', '/');
  vi.unstubAllEnvs();
  vi.resetModules();
  vi.restoreAllMocks();
});

describe('OIDC callback', () => {
  it('rejects a callback with a mismatched state and clears PKCE session data', async () => {
    const auth = await loadOidcAuth();
    sessionStorage.setItem('axplm.oidc_state', 'expected-state');
    sessionStorage.setItem('axplm.pkce_verifier', 'verifier');
    window.history.replaceState({}, '', '/auth/callback?code=auth-code&state=wrong-state');

    await expect(auth.initializeAuth()).rejects.toThrow('OIDC state validation failed');
    expect(sessionStorage.getItem('axplm.oidc_state')).toBeNull();
    expect(sessionStorage.getItem('axplm.pkce_verifier')).toBeNull();
  });

  it('exchanges a valid callback and stores the authenticated session', async () => {
    const auth = await loadOidcAuth();
    const accessToken = tokenWithClaims({
      sub: 'user-123',
      name: 'PLM Engineer',
      exp: Math.floor(Date.now() / 1000) + 3600,
      realm_access: { roles: ['plm:engineer'] },
      site_ids: ['site-1'],
      project_ids: ['project-1'],
    });
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(JSON.stringify({ access_token: accessToken, refresh_token: 'refresh-123', expires_in: 3600 }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    );
    sessionStorage.setItem('axplm.oidc_state', 'valid-state');
    sessionStorage.setItem('axplm.pkce_verifier', 'valid-verifier');
    window.history.replaceState({}, '', '/auth/callback?code=auth-code&state=valid-state');

    await expect(auth.initializeAuth()).resolves.toEqual({
      sub: 'user-123',
      name: 'PLM Engineer',
      roles: ['plm:engineer'],
      siteIds: ['site-1'],
      projectIds: ['project-1'],
    });

    const [url, request] = fetchMock.mock.calls[0];
    const body = new URLSearchParams(String(request?.body));
    expect(url).toBe('http://localhost:8081/realms/ax-enterprise/protocol/openid-connect/token');
    expect(body.get('grant_type')).toBe('authorization_code');
    expect(body.get('client_id')).toBe('ax-plm-web');
    expect(body.get('code')).toBe('auth-code');
    expect(body.get('code_verifier')).toBe('valid-verifier');
    expect(body.get('redirect_uri')).toBe(`${window.location.origin}/auth/callback`);
    expect(sessionStorage.getItem('axplm.access_token')).toBe(accessToken);
    expect(sessionStorage.getItem('axplm.refresh_token')).toBe('refresh-123');
    expect(sessionStorage.getItem('axplm.oidc_state')).toBeNull();
    expect(sessionStorage.getItem('axplm.pkce_verifier')).toBeNull();
    expect(auth.authHeaders()).toEqual({ Authorization: `Bearer ${accessToken}` });
    expect(window.location.pathname).toBe('/');
  });
});
