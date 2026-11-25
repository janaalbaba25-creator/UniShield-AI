import { initializeApp, getApps } from 'firebase/app';
import { CustomProvider, getToken, initializeAppCheck, onTokenChanged, ReCaptchaV3Provider } from 'firebase/app-check';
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
  appCheckInitialized: boolean;
  appCheckReady: boolean;
  appCheckError: string | null;
  appCheckProvider: 'local-debug' | 'recaptcha-v3' | null;
  appCheckTokenStatus: 'not-configured' | 'pending' | 'verified' | 'failed';
  appCheckTokenError: string | null;
  aiInferenceVerified: boolean;
  verifiedInferenceSource: 'on_device' | 'in_cloud' | null;
};

let appCheckInitialized = false;
let appCheckReady = false;
let appCheckError: string | null = null;
let appCheckProvider: 'local-debug' | 'recaptcha-v3' | null = null;
let appCheckTokenStatus: 'not-configured' | 'pending' | 'verified' | 'failed' = 'not-configured';
let appCheckTokenError: string | null = null;
const statusListeners = new Set<() => void>();
export const firebaseStatus: FirebaseStatus = {
  configured,
  firebaseAppInitialized: Boolean(app),
  firebaseConfigError: appConfigError,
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
  onTokenChanged(instance, result => {
    appCheckTokenStatus = result.token ? 'verified' : 'failed';
    appCheckTokenError = result.token ? null : 'Firebase returned an empty App Check token.';
    appCheckReady = Boolean(result.token);
    syncAppCheckStatus();
    notifyStatusChange();
  }, error => {
    appCheckTokenStatus = 'failed';
    appCheckTokenError = safeErrorMessage(error);
    appCheckReady = false;
    syncAppCheckStatus();
    notifyStatusChange();
  });
  void getToken(instance).catch(error => {
    appCheckTokenStatus = 'failed';
    appCheckTokenError = safeErrorMessage(error);
    appCheckReady = false;
    syncAppCheckStatus();
    notifyStatusChange();
  });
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

export function getFirebaseAI(): AI {
  if (appConfigError) throw new Error(appConfigError);
  if (!app) throw new Error('Firebase web app is not configured. Set the VITE_FIREBASE_* values in frontend/.env.local.');
  if (!appCheckReady) {
    if (appCheckTokenError) throw new Error(`Firebase App Check token verification failed: ${appCheckTokenError}`);
    if (appCheckInitialized) throw new Error('Firebase App Check token verification is still pending. Retry after the status check completes.');
    throw new Error(appCheckError
      ? `Firebase App Check could not initialize: ${appCheckError}`
      : 'Firebase AI is unavailable until App Check is initialized and verified for this environment.');
  }
  return getAI(app, { backend: new GoogleAIBackend() });
}
