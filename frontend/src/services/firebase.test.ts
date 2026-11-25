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
  const ReCaptchaV3Provider = vi.fn(function (siteKey: string) { return { kind: 'recaptcha-v3', siteKey }; });
  vi.doMock('firebase/app-check', () => ({ initializeAppCheck, getToken, onTokenChanged, CustomProvider, ReCaptchaV3Provider }));
  return { initializeAppCheck, getToken, onTokenChanged, CustomProvider, ReCaptchaV3Provider };
}

describe('Firebase web app initialization', () => {
  it('initializes Firebase configuration without claiming App Check or AI readiness when App Check settings are absent', async () => {
    stubFirebaseConfig();
    vi.stubEnv('VITE_RECAPTCHA_V3_SITE_KEY', '');

    const { configured, firebaseStatus } = await import('./firebase');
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

  it('keeps the production reCAPTCHA path separate from the debug provider', async () => {
    stubFirebaseConfig();
    vi.stubEnv('VITE_RECAPTCHA_V3_SITE_KEY', 'test-site-key');
    vi.stubEnv('DEV', false);
    vi.stubEnv('PROD', true);
    stubBrowser('localhost');
    const mocks = mockAppCheck();

    const { firebaseStatus } = await import('./firebase');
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
    const apiKeyError = new Error('API_KEY_INVALID: apiKey=AIzaEXAMPLESECRET1234567890123456789');

    const { firebaseStatus, getFirebaseAI } = await import('./firebase');

    const onError = mocks.onTokenChanged.mock.calls[0][2];
    onError(apiKeyError);
    expect(firebaseStatus.appCheckInitialized).toBe(true);
    expect(firebaseStatus.appCheckReady).toBe(false);
    expect(firebaseStatus.appCheckTokenError).toContain('API_KEY_INVALID');
    expect(firebaseStatus.appCheckTokenError).not.toContain('AIza');
    expect(firebaseStatus.aiInferenceVerified).toBe(false);
    expect(() => getFirebaseAI()).toThrow('Firebase App Check token verification failed');
  });
});
