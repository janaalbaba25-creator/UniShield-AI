import { initializeApp, getApps } from 'firebase/app';
import { CustomProvider, getToken, initializeAppCheck, onTokenChanged, ReCaptchaEnterpriseProvider, ReCaptchaV3Provider } from 'firebase/app-check';
import { getAI, GoogleAIBackend, type AI } from 'firebase/ai';

const env = import.meta.env;
export const configured = Boolean(env.VITE_FIREBASE_API_KEY && env.VITE_FIREBASE_PROJECT_ID && env.VITE_FIREBASE_APP_ID);
const firebaseConfig = {
  apiKey: env.VITE_FIREBASE_API_KEY,
  authDomain: env.VITE_FIREBASE_AUTH_DOMAIN,
  projectId: env.VITE_FIREBASE_PROJECT_ID,
  storageBucket: env.VITE_FIREBASE_STORAGE_BUCKET,
  appId: env.VITE_FIREBASE_APP_ID,
  messagingSenderId: env.VITE_FIREBASE_MESSAGING_SENDER_ID,
};

let appConfigError: string | null = null;
let app: ReturnType<typeof initializeApp> | null = null;
if (configured) {
  try {
    const defaultApp = getApps().find(candidate => candidate.name === '[DEFAULT]');
    if (defaultApp) {
      const changedConfig = Object.keys(firebaseConfig).some(key => {
        const value = firebaseConfig[key as keyof typeof firebaseConfig];
        return Boolean(value) && defaultApp.options[key as keyof typeof firebaseConfig] !== value;
      });
      if (changedConfig) throw new Error('Firebase is already initialized with a different web configuration. Fully restart the Vite development server.');
      app = defaultApp;
    } else {
      app = initializeApp(firebaseConfig);
    }
  } catch (error) {
    appConfigError = safeErrorMessage(error);
  }
}

type FirebaseStatus = {
  configured: boolean;
  firebaseAppInitialized: boolean;
  firebaseConfigError: string | null;
  appCheckEnterpriseSiteKeyConfigured: boolean;
  appCheckInitialized: boolean;
  appCheckReady: boolean;
  appCheckError: string | null;
  appCheckProvider: 'local-debug' | 'recaptcha-enterprise' | 'recaptcha-v3' | null;
  appCheckTokenStatus: 'not-configured' | 'pending' | 'verified' | 'failed';
  appCheckTokenError: string | null;
  aiInferenceVerified: boolean;
  verifiedInferenceSource: 'on_device' | 'in_cloud' | null;
};

let appCheckInitialized = false;
let appCheckReady = false;
let appCheckError: string | null = null;
let appCheckProvider: 'local-debug' | 'recaptcha-enterprise' | 'recaptcha-v3' | null = null;
let appCheckTokenStatus: 'not-configured' | 'pending' | 'verified' | 'failed' = 'not-configured';
let appCheckTokenError: string | null = null;
const statusListeners = new Set<() => void>();
export const firebaseStatus: FirebaseStatus = {
  configured,
  firebaseAppInitialized: Boolean(app),
  firebaseConfigError: appConfigError,
  appCheckEnterpriseSiteKeyConfigured: Boolean(env.VITE_RECAPTCHA_ENTERPRISE_SITE_KEY),
  appCheckInitialized,
  appCheckReady,
  appCheckError,
  appCheckProvider,
  appCheckTokenStatus,
  appCheckTokenError,
  aiInferenceVerified: false,
  verifiedInferenceSource: null,
};

function notifyStatusChange() {
  statusListeners.forEach(listener => listener());
}

function syncAppCheckStatus() {
  firebaseStatus.appCheckInitialized = appCheckInitialized;
  firebaseStatus.appCheckReady = appCheckReady;
  firebaseStatus.appCheckError = appCheckError;
  firebaseStatus.appCheckProvider = appCheckProvider;
  firebaseStatus.appCheckTokenStatus = appCheckTokenStatus;
  firebaseStatus.appCheckTokenError = appCheckTokenError;
}

function safeErrorMessage(error: unknown): string {
  const message = error instanceof Error ? error.message : 'Firebase service request failed.';
  return message
    .replace(/AIza[\w-]{20,}/g, '[redacted]')
    .replace(/\b[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\b/gi, '[redacted]')
    .replace(/([?&]key=)[^&\s]+/gi, '$1[redacted]');
}

function verifyAppCheckToken(instance: ReturnType<typeof initializeAppCheck>) {
  appCheckReady = false;
  appCheckTokenStatus = 'pending';
  syncAppCheckStatus();
  notifyStatusChange();
  const acceptToken = (token: string | undefined) => {
    if (typeof token !== 'string' || token.trim().length === 0) {
      appCheckTokenStatus = 'failed';
      appCheckTokenError = 'Firebase returned an empty App Check token.';
      appCheckReady = false;
    } else {
      appCheckTokenStatus = 'verified';
      appCheckTokenError = null;
      appCheckReady = true;
    }
    syncAppCheckStatus();
    notifyStatusChange();
  };
  const rejectToken = (error: unknown) => {
    appCheckTokenStatus = 'failed';
    appCheckTokenError = safeErrorMessage(error);
    appCheckReady = false;
    syncAppCheckStatus();
    notifyStatusChange();
  };

  // Keep the listener for token refreshes, but base initial readiness on the
  // actual SDK request result. A listener callback is not a substitute for
  // confirming the explicit token acquisition completed successfully.
  onTokenChanged(instance, result => acceptToken(result.token), rejectToken);
  // Use the SDK cache when a valid token already exists. Auto-refresh is
  // enabled on the production provider, so forcing a new attestation on every
  // page load would consume reCAPTCHA quota without improving readiness.
  void getToken(instance)
    .then(result => acceptToken(result.token))
    .catch(rejectToken);
}
const localLoopbackHost = typeof window !== 'undefined'
  && ['localhost', '127.0.0.1', '::1', '[::1]'].includes(window.location.hostname);
if (app && typeof window !== 'undefined') {
  try {
    if (import.meta.env.DEV && !import.meta.env.PROD && localLoopbackHost) {
      // Firebase App Check's debug mode bypasses provider.getToken(); CustomProvider
      // supplies the required provider option without a reCAPTCHA key or fake token.
      (self as typeof self & { FIREBASE_APPCHECK_DEBUG_TOKEN: boolean }).FIREBASE_APPCHECK_DEBUG_TOKEN = true;
      const initialized = initializeAppCheck(app, {
        provider: new CustomProvider({
          getToken: async () => { throw new Error('Local App Check debug token flow was not active.'); },
        }),
        isTokenAutoRefreshEnabled: false,
      });
      if (!initialized) throw new Error('Firebase App Check did not return an initialized instance.');
      appCheckInitialized = true;
      appCheckProvider = 'local-debug';
      verifyAppCheckToken(initialized);
    } else if (env.VITE_RECAPTCHA_ENTERPRISE_SITE_KEY) {
      const initialized = initializeAppCheck(app, {
        provider: new ReCaptchaEnterpriseProvider(env.VITE_RECAPTCHA_ENTERPRISE_SITE_KEY),
        isTokenAutoRefreshEnabled: true,
      });
      if (!initialized) throw new Error('Firebase App Check did not return an initialized instance.');
      appCheckInitialized = true;
      appCheckProvider = 'recaptcha-enterprise';
      verifyAppCheckToken(initialized);
    } else if (env.VITE_RECAPTCHA_V3_SITE_KEY) {
      const initialized = initializeAppCheck(app, {
        provider: new ReCaptchaV3Provider(env.VITE_RECAPTCHA_V3_SITE_KEY),
        isTokenAutoRefreshEnabled: false,
      });
      if (!initialized) throw new Error('Firebase App Check did not return an initialized instance.');
      appCheckInitialized = true;
      appCheckProvider = 'recaptcha-v3';
      verifyAppCheckToken(initialized);
    }
  } catch (error) {
    appCheckProvider = null;
    appCheckInitialized = false;
    appCheckReady = false;
    appCheckTokenStatus = 'failed';
    appCheckError = safeErrorMessage(error);
    syncAppCheckStatus();
  }
}

export function getFirebaseStatus() {
  return { ...firebaseStatus };
}

export function subscribeFirebaseStatus(listener: () => void) {
  statusListeners.add(listener);
  return () => { statusListeners.delete(listener); };
}

export function markFirebaseInferenceVerified(source: 'on_device' | 'in_cloud') {
  firebaseStatus.aiInferenceVerified = true;
  firebaseStatus.verifiedInferenceSource = source;
  notifyStatusChange();
}

export function getFirebaseAICloudReadinessError(): string | null {
  if (!configured) return 'Firebase web app configuration is missing required VITE_FIREBASE_* values in this build.';
  if (!app) return appConfigError
    ? `Firebase web app initialization failed: ${appConfigError}`
    : 'Firebase web app did not initialize.';
  if (appCheckTokenError) return `Firebase App Check token verification failed: ${appCheckTokenError}`;
  if (!appCheckReady) {
    if (appCheckInitialized) return 'Firebase App Check token exchange is still pending. Retry when diagnostics reports a returned token.';
    if (!env.VITE_RECAPTCHA_ENTERPRISE_SITE_KEY && appCheckProvider === null) {
      return 'Firebase App Check was not initialized: VITE_RECAPTCHA_ENTERPRISE_SITE_KEY is missing from this build. Add the public site key to the frontend build environment and rebuild.';
    }
    return appCheckError
      ? `Firebase App Check could not initialize: ${appCheckError}`
      : 'Firebase AI is unavailable until App Check is initialized and returns a token.';
  }
  if (appCheckProvider === 'recaptcha-v3') {
    return 'Firebase AI Logic on Web requires the reCAPTCHA Enterprise App Check provider; reCAPTCHA v3 is not accepted for this cloud path.';
  }
  if (appCheckProvider === 'local-debug' && !(import.meta.env.DEV && !import.meta.env.PROD && localLoopbackHost)) {
    return 'The App Check debug provider is restricted to local loopback development.';
  }
  if (appCheckProvider !== 'recaptcha-enterprise' && appCheckProvider !== 'local-debug') {
    return 'Firebase AI Logic requires a supported App Check provider for this environment.';
  }
  return null;
}

export function isFirebaseAICloudReady(): boolean {
  return getFirebaseAICloudReadinessError() === null;
}

export function getFirebaseAI(requireVerifiedAppCheck = true): AI {
  if (appConfigError) throw new Error(appConfigError);
  if (!app) throw new Error('Firebase web app is not configured. Set the VITE_FIREBASE_* values in frontend/.env.local.');
  if (requireVerifiedAppCheck) {
    const cloudReadinessError = getFirebaseAICloudReadinessError();
    if (cloudReadinessError) throw new Error(cloudReadinessError);
  }
  return getAI(app, { backend: new GoogleAIBackend() });
}
