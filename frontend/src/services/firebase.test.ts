import { afterEach, describe, expect, it, vi } from 'vitest';
import { deleteApp, getApps, initializeApp } from 'firebase/app';

afterEach(async () => {
  await Promise.all(getApps().map(app => deleteApp(app)));
  vi.doUnmock('firebase/app-check');
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
  vi.resetModules();
});

function stubFirebaseConfig() {
  vi.stubEnv('VITE_FIREBASE_API_KEY', 'test-web-api-key');
  vi.stubEnv('VITE_FIREBASE_AUTH_DOMAIN', 'test-project.firebaseapp.com');
  vi.stubEnv('VITE_FIREBASE_PROJECT_ID', 'test-project');
  vi.stubEnv('VITE_FIREBASE_STORAGE_BUCKET', 'test-project.firebasestorage.app');
  vi.stubEnv('VITE_FIREBASE_MESSAGING_SENDER_ID', '517000000000');
  vi.stubEnv('VITE_FIREBASE_APP_ID', '1:517000000000:web:testapp');
}

function stubBrowser(hostname: string) {
  vi.stubGlobal('window', { location: { hostname } });
  vi.stubGlobal('self', {});
}

function mockAppCheck() {
  const initializeAppCheck = vi.fn((app: unknown, options: unknown) => ({
    app,
    options,
    debugTokenAtInitialization: (globalThis as typeof globalThis & { self?: { FIREBASE_APPCHECK_DEBUG_TOKEN?: boolean } }).self?.FIREBASE_APPCHECK_DEBUG_TOKEN,
  }));
  const getToken = vi.fn(async () => ({ token: 'mock-app-check-token' }));
  const onTokenChanged = vi.fn((
    _app: unknown,
    _onNext: (result: { token: string }) => void,
    _onError: (error: Error) => void,
  ) => vi.fn());
  const CustomProvider = vi.fn(function (options: unknown) { return { kind: 'custom', options }; });
  const ReCaptchaEnterpriseProvider = vi.fn(function (siteKey: string) { return { kind: 'recaptcha-enterprise', siteKey }; });
  const ReCaptchaV3Provider = vi.fn(function (siteKey: string) { return { kind: 'recaptcha-v3', siteKey }; });
  vi.doMock('firebase/app-check', () => ({ initializeAppCheck, getToken, onTokenChanged, CustomProvider, ReCaptchaEnterpriseProvider, ReCaptchaV3Provider }));
  return { initializeAppCheck, getToken, onTokenChanged, CustomProvider, ReCaptchaEnterpriseProvider, ReCaptchaV3Provider };
}

describe('Firebase web app initialization', () => {
  it('initializes Firebase configuration without claiming App Check or AI readiness when App Check settings are absent', async () => {
    stubFirebaseConfig();
    vi.stubEnv('VITE_RECAPTCHA_ENTERPRISE_SITE_KEY', '');
    vi.stubEnv('VITE_RECAPTCHA_V3_SITE_KEY', '');
    vi.stubEnv('PROD', true);
    vi.stubEnv('DEV', false);
    stubBrowser('unishield-ai-frontend-demo.vercel.app');

    const { configured, firebaseStatus, getFirebaseAICloudReadinessError } = await import('./firebase');
    const app = getApps()[0];

    expect(configured).toBe(true);
    expect(app.options).toMatchObject({
      apiKey: 'test-web-api-key',
      authDomain: 'test-project.firebaseapp.com',
      projectId: 'test-project',
      storageBucket: 'test-project.firebasestorage.app',
      messagingSenderId: '517000000000',
      appId: '1:517000000000:web:testapp',
    });
    expect(firebaseStatus.appCheckReady).toBe(false);
    expect(firebaseStatus.appCheckProvider).toBeNull();
    expect(firebaseStatus.appCheckTokenStatus).toBe('not-configured');
    expect(firebaseStatus.appCheckEnterpriseSiteKeyConfigured).toBe(false);
    expect(getFirebaseAICloudReadinessError()).toContain('VITE_RECAPTCHA_ENTERPRISE_SITE_KEY is missing from this build');
    expect(firebaseStatus.aiInferenceVerified).toBe(false);
  });

  it('rejects a stale default Firebase app initialized with different environment values', async () => {
    stubFirebaseConfig();
    initializeApp({ apiKey: 'stale-key', projectId: 'stale-project', appId: '1:1:web:stale' });

    const { firebaseStatus, getFirebaseAI } = await import('./firebase');

    expect(firebaseStatus.configured).toBe(true);
    expect(firebaseStatus.firebaseAppInitialized).toBe(false);
    expect(firebaseStatus.firebaseConfigError).toContain('Fully restart the Vite development server');
    expect(() => getFirebaseAI()).toThrow('different web configuration');
  });

  it('initializes the local debug path without a reCAPTCHA site key and sets the SDK debug flag first', async () => {
    stubFirebaseConfig();
    vi.stubEnv('VITE_RECAPTCHA_V3_SITE_KEY', '');
    vi.stubEnv('DEV', true);
    vi.stubEnv('PROD', false);
    stubBrowser('127.0.0.1');
    const mocks = mockAppCheck();

    const { firebaseStatus } = await import('./firebase');
    const [, options] = mocks.initializeAppCheck.mock.calls[0];
    const onNext = mocks.onTokenChanged.mock.calls[0][1];
    onNext({ token: 'mock-app-check-token' });

    expect(mocks.initializeAppCheck).toHaveBeenCalledOnce();
    expect(mocks.initializeAppCheck.mock.results[0].value.debugTokenAtInitialization).toBe(true);
    expect((options as { provider: { kind: string } }).provider.kind).toBe('custom');
    expect((options as { isTokenAutoRefreshEnabled: boolean }).isTokenAutoRefreshEnabled).toBe(false);
    expect(mocks.CustomProvider).toHaveBeenCalledOnce();
    expect(mocks.ReCaptchaV3Provider).not.toHaveBeenCalled();
    expect(firebaseStatus.appCheckReady).toBe(true);
    expect(firebaseStatus.appCheckProvider).toBe('local-debug');
    expect(mocks.getToken).toHaveBeenCalledOnce();
    expect(firebaseStatus.appCheckTokenStatus).toBe('verified');
    expect(firebaseStatus.aiInferenceVerified).toBe(false);
  });

  it('does not enable debug mode on a non-loopback development host', async () => {
    stubFirebaseConfig();
    vi.stubEnv('VITE_RECAPTCHA_V3_SITE_KEY', '');
    vi.stubEnv('DEV', true);
    vi.stubEnv('PROD', false);
    stubBrowser('192.168.1.20');
    const mocks = mockAppCheck();

    const { firebaseStatus } = await import('./firebase');

    expect(mocks.initializeAppCheck).not.toHaveBeenCalled();
    expect((globalThis as typeof globalThis & { self: { FIREBASE_APPCHECK_DEBUG_TOKEN?: boolean } }).self.FIREBASE_APPCHECK_DEBUG_TOKEN).toBeUndefined();
    expect(firebaseStatus.appCheckReady).toBe(false);
    expect(firebaseStatus.aiInferenceVerified).toBe(false);
  });

  it('does not enable the debug path in a production build when App Check settings are absent', async () => {
    stubFirebaseConfig();
    vi.stubEnv('VITE_RECAPTCHA_V3_SITE_KEY', '');
    vi.stubEnv('DEV', false);
    vi.stubEnv('PROD', true);
    stubBrowser('localhost');
    const mocks = mockAppCheck();

    const { firebaseStatus } = await import('./firebase');

    expect(mocks.initializeAppCheck).not.toHaveBeenCalled();
    expect((globalThis as typeof globalThis & { self: { FIREBASE_APPCHECK_DEBUG_TOKEN?: boolean } }).self.FIREBASE_APPCHECK_DEBUG_TOKEN).toBeUndefined();
    expect(firebaseStatus.appCheckReady).toBe(false);
    expect(firebaseStatus.appCheckProvider).toBeNull();
    expect(firebaseStatus.aiInferenceVerified).toBe(false);
  });

  it('does not accept a reCAPTCHA v3 token for Firebase AI Logic cloud inference', async () => {
    stubFirebaseConfig();
    vi.stubEnv('VITE_RECAPTCHA_V3_SITE_KEY', 'test-site-key');
    vi.stubEnv('DEV', false);
    vi.stubEnv('PROD', true);
    stubBrowser('localhost');
    const mocks = mockAppCheck();

    const { firebaseStatus, getFirebaseAI, isFirebaseAICloudReady, getFirebaseAICloudReadinessError } = await import('./firebase');
    const [, options] = mocks.initializeAppCheck.mock.calls[0];
    const onNext = mocks.onTokenChanged.mock.calls[0][1];
    onNext({ token: 'mock-app-check-token' });

    expect(mocks.initializeAppCheck).toHaveBeenCalledOnce();
    expect(mocks.ReCaptchaV3Provider).toHaveBeenCalledWith('test-site-key');
    expect((options as { provider: { kind: string } }).provider.kind).toBe('recaptcha-v3');
    expect(mocks.CustomProvider).not.toHaveBeenCalled();
    expect((globalThis as typeof globalThis & { self: { FIREBASE_APPCHECK_DEBUG_TOKEN?: boolean } }).self.FIREBASE_APPCHECK_DEBUG_TOKEN).toBeUndefined();
    expect(firebaseStatus.appCheckReady).toBe(true);
    expect(firebaseStatus.appCheckProvider).toBe('recaptcha-v3');
    expect(isFirebaseAICloudReady()).toBe(false);
    expect(getFirebaseAICloudReadinessError()).toContain('reCAPTCHA Enterprise');
    expect(() => getFirebaseAI()).toThrow('reCAPTCHA Enterprise');
  });

  it('prefers the official Firebase AI Logic web production provider when its site key is configured', async () => {
    stubFirebaseConfig();
    vi.stubEnv('VITE_RECAPTCHA_ENTERPRISE_SITE_KEY', 'test-enterprise-site-key');
    vi.stubEnv('VITE_RECAPTCHA_V3_SITE_KEY', 'test-v3-site-key');
    vi.stubEnv('DEV', false);
    vi.stubEnv('PROD', true);
    stubBrowser('localhost');
    const mocks = mockAppCheck();

    const { firebaseStatus, isFirebaseAICloudReady } = await import('./firebase');
    const [, options] = mocks.initializeAppCheck.mock.calls[0];
    const onNext = mocks.onTokenChanged.mock.calls[0][1];
    onNext({ token: 'mock-app-check-token' });

    expect(mocks.ReCaptchaEnterpriseProvider).toHaveBeenCalledWith('test-enterprise-site-key');
    expect(mocks.ReCaptchaV3Provider).not.toHaveBeenCalled();
    expect((options as { provider: { kind: string } }).provider.kind).toBe('recaptcha-enterprise');
    expect(mocks.initializeAppCheck.mock.calls[0][0]).toBe(getApps()[0]);
    expect(mocks.getToken).toHaveBeenCalledWith(mocks.initializeAppCheck.mock.results[0].value);
    expect(firebaseStatus.appCheckProvider).toBe('recaptcha-enterprise');
    expect(firebaseStatus.appCheckEnterpriseSiteKeyConfigured).toBe(true);
    expect(firebaseStatus.appCheckReady).toBe(true);
    expect(isFirebaseAICloudReady()).toBe(true);
  });

  it('marks App Check ready from a successful explicit token request without depending on the listener callback', async () => {
    stubFirebaseConfig();
    vi.stubEnv('VITE_RECAPTCHA_ENTERPRISE_SITE_KEY', 'test-enterprise-site-key');
    vi.stubEnv('DEV', false);
    vi.stubEnv('PROD', true);
    stubBrowser('unishield-ai-frontend-demo.vercel.app');
    const mocks = mockAppCheck();
    let resolveToken!: (value: { token: string }) => void;
    mocks.getToken.mockReturnValue(new Promise(resolve => { resolveToken = resolve; }));

    const { firebaseStatus } = await import('./firebase');
    expect(firebaseStatus.appCheckInitialized).toBe(true);
    expect(firebaseStatus.appCheckTokenStatus).toBe('pending');
    expect(firebaseStatus.appCheckReady).toBe(false);

    resolveToken({ token: 'actual-sdk-token-result' });
    await vi.waitFor(() => expect(firebaseStatus.appCheckReady).toBe(true));
    expect(firebaseStatus.appCheckTokenStatus).toBe('verified');
    expect(firebaseStatus.appCheckTokenError).toBeNull();
  });

  it('does not mark App Check ready when the explicit token request returns an empty token', async () => {
    stubFirebaseConfig();
    vi.stubEnv('VITE_RECAPTCHA_ENTERPRISE_SITE_KEY', 'test-enterprise-site-key');
    vi.stubEnv('DEV', false);
    vi.stubEnv('PROD', true);
    stubBrowser('unishield-ai-frontend-demo.vercel.app');
    const mocks = mockAppCheck();
    mocks.getToken.mockResolvedValue({ token: '' });

    const { firebaseStatus } = await import('./firebase');
    await vi.waitFor(() => expect(firebaseStatus.appCheckTokenStatus).toBe('failed'));
    expect(mocks.getToken).toHaveBeenCalledWith(mocks.initializeAppCheck.mock.results[0].value);
    expect(firebaseStatus.appCheckReady).toBe(false);
    expect(firebaseStatus.appCheckTokenError).toContain('empty App Check token');
  });

  it('keeps production cloud inference blocked when the Enterprise token exchange fails', async () => {
    stubFirebaseConfig();
    vi.stubEnv('VITE_RECAPTCHA_ENTERPRISE_SITE_KEY', 'test-enterprise-site-key');
    vi.stubEnv('DEV', false);
    vi.stubEnv('PROD', true);
    stubBrowser('unishield-ai-frontend-demo.vercel.app');
    const mocks = mockAppCheck();
    mocks.getToken.mockRejectedValue(new Error('appCheck/recaptcha-error: site key or hostname rejected'));

    const { firebaseStatus, isFirebaseAICloudReady, getFirebaseAICloudReadinessError } = await import('./firebase');
    await vi.waitFor(() => expect(firebaseStatus.appCheckTokenStatus).toBe('failed'));
    expect(firebaseStatus.appCheckInitialized).toBe(true);
    expect(firebaseStatus.appCheckProvider).toBe('recaptcha-enterprise');
    expect(firebaseStatus.appCheckReady).toBe(false);
    expect(isFirebaseAICloudReady()).toBe(false);
    expect(getFirebaseAICloudReadinessError()).toContain('site key or hostname rejected');
  });

  it('allows Firebase AI client initialization for local-only inference without claiming App Check readiness', async () => {
    stubFirebaseConfig();
    vi.stubEnv('VITE_RECAPTCHA_V3_SITE_KEY', '');
    vi.stubEnv('VITE_RECAPTCHA_ENTERPRISE_SITE_KEY', '');
    vi.stubEnv('DEV', false);
    vi.stubEnv('PROD', true);
    stubBrowser('unishield-ai-frontend-demo.vercel.app');
    mockAppCheck();

    const { firebaseStatus, getFirebaseAI } = await import('./firebase');

    expect(() => getFirebaseAI(false)).not.toThrow();
    expect(firebaseStatus.appCheckReady).toBe(false);
    expect(firebaseStatus.aiInferenceVerified).toBe(false);
  });

  it('does not claim App Check ready when initializeAppCheck throws', async () => {
    stubFirebaseConfig();
    vi.stubEnv('VITE_RECAPTCHA_V3_SITE_KEY', '');
    vi.stubEnv('DEV', true);
    vi.stubEnv('PROD', false);
    stubBrowser('localhost');
    const mocks = mockAppCheck();
    mocks.initializeAppCheck.mockImplementation(() => { throw new Error('initialization failed'); });

    const { firebaseStatus } = await import('./firebase');

    expect(firebaseStatus.appCheckReady).toBe(false);
    expect(firebaseStatus.appCheckInitialized).toBe(false);
    expect(firebaseStatus.appCheckProvider).toBeNull();
    expect(firebaseStatus.appCheckError).toBe('initialization failed');
    expect(firebaseStatus.aiInferenceVerified).toBe(false);
  });

  it('does not report App Check verified when the token listener reports a rejected exchange', async () => {
    stubFirebaseConfig();
    vi.stubEnv('VITE_RECAPTCHA_V3_SITE_KEY', '');
    vi.stubEnv('DEV', true);
    vi.stubEnv('PROD', false);
    stubBrowser('localhost');
    const mocks = mockAppCheck();
    const fakeApiKey = `AIza${'A'.repeat(35)}`;
    const apiKeyError = new Error(`API_KEY_INVALID: apiKey=${fakeApiKey}`);
    mocks.getToken.mockRejectedValue(apiKeyError);

    const { firebaseStatus, getFirebaseAI } = await import('./firebase');

    await vi.waitFor(() => expect(firebaseStatus.appCheckTokenStatus).toBe('failed'));
    expect(mocks.getToken).toHaveBeenCalledWith(mocks.initializeAppCheck.mock.results[0].value);
    expect(firebaseStatus.appCheckInitialized).toBe(true);
    expect(firebaseStatus.appCheckReady).toBe(false);
    expect(firebaseStatus.appCheckTokenError).toContain('API_KEY_INVALID');
    expect(firebaseStatus.appCheckTokenError).not.toContain('AIza');
    expect(firebaseStatus.aiInferenceVerified).toBe(false);
    expect(() => getFirebaseAI()).toThrow('Firebase App Check token verification failed');
  });
});
