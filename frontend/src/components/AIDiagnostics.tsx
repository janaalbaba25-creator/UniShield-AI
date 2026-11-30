import { useEffect, useState } from 'react';
import { describeInferenceSource, inspectLocalModelAvailability, testInferencePath, type LocalModelDiagnostic } from '../services/ai';
import { getFirebaseAICloudReadinessError, getFirebaseStatus, isFirebaseAICloudReady, subscribeFirebaseStatus } from '../services/firebase';
import type { Scan } from '../types';

type Props = {
  scan: Scan | null;
  latestSource: 'ON_DEVICE' | 'IN_CLOUD' | null;
  latestMode: 'HYBRID' | 'ON_DEVICE_ONLY' | 'CLOUD_ONLY' | null;
  latestFallbackReason: string;
  latestSuccessAt: string | null;
};
type TestResult = { path: 'ON_DEVICE' | 'IN_CLOUD' | 'HYBRID'; mode: 'HYBRID' | 'ON_DEVICE_ONLY' | 'CLOUD_ONLY'; source: 'ON_DEVICE' | 'IN_CLOUD'; summary: string; fallbackReason?: string; completedAt: string };

function errorCategory(message: string): string {
  if (/app check|api_key_invalid|attestation|recaptcha/i.test(message)) return 'App Check / Firebase configuration';
  if (/quota|rate.?limit|429/i.test(message)) return 'Model quota or rate limit';
  if (/prompt api|local model|on-device|device model/i.test(message)) return 'On-device model';
  if (/\b401\b|\b403\b|permission denied|api not enabled|not been used in project/i.test(message)) return 'Firebase API permission or activation';
  if (/\b404\b|model.*not found|unknown model/i.test(message)) return 'Firebase AI Logic model configuration';
  if (/\b400\b|invalid argument|invalid request|schema/i.test(message)) return 'Firebase AI Logic request configuration';
  if (/network|fetch|timeout|timed out/i.test(message)) return 'Network or timeout';
  return 'Firebase AI Logic request';
}

function safeDiagnosticText(value: string): string {
  return value
    .replace(/AIza[\w-]{20,}/g, '[redacted]')
    .replace(/\b[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\b/gi, '[redacted]')
    .replace(/([?&]key=)[^&\s]+/gi, '$1[redacted]')
    .replace(/(Bearer\s+)[A-Za-z0-9._~+/-]+=*/gi, '$1[redacted]');
}

export default function AIDiagnostics({ scan, latestSource, latestMode, latestFallbackReason, latestSuccessAt }: Props) {
  const [device, setDevice] = useState<LocalModelDiagnostic | null>(null);
  const [deviceCheckError, setDeviceCheckError] = useState('');
  const [initialization, setInitialization] = useState('Not started');
  const [progress, setProgress] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [outcome, setOutcome] = useState<{ passed: boolean; message: string; test?: TestResult } | null>(null);
  const [firebase, setFirebase] = useState(getFirebaseStatus());
  const cloudReady = isFirebaseAICloudReady();

  useEffect(() => subscribeFirebaseStatus(() => setFirebase(getFirebaseStatus())), []);
  useEffect(() => {
    let active = true;
    void inspectLocalModelAvailability().then(result => {
      if (active) {
        setDevice(result);
        setDeviceCheckError('');
      }
    }).catch(error => {
      if (active) setDeviceCheckError(error instanceof Error ? error.message : 'Could not inspect Chrome model availability.');
    });
    return () => { active = false; };
  }, []);

  const runTest = async (path: 'ON_DEVICE' | 'IN_CLOUD' | 'HYBRID') => {
    if (!scan || busy) return;
    setBusy(true);
    setOutcome(null);
    if (path !== 'IN_CLOUD') {
      setInitialization('Initializing the local model; Chrome may download it now.');
      setProgress(0);
    }
    try {
      const result = await testInferencePath(scan, path, value => {
        setProgress(value);
        setInitialization(value >= 1 ? 'Model initialization complete.' : `Model download/initialization: ${Math.round(value * 100)}%`);
      });
      if (path !== 'HYBRID' && result.source !== path) throw new Error(`Firebase reported ${result.source}; this ${path} test was not passed.`);
      if (path === 'ON_DEVICE') setInitialization('Model initialized and returned an on-device response.');
      if (path === 'HYBRID') setInitialization(`Preferred inference completed as ${result.source}; the Firebase source is verified.`);
      setOutcome({
        passed: true,
        message: path === 'HYBRID'
          ? `Real response received for PREFER_ON_DEVICE. Firebase verified ${result.source}; actual path: ${result.mode}.`
          : `Real Firebase response received; SDK source verified as ${result.source}.`,
        test: { path, mode: result.mode, source: result.source, summary: result.answer.summary, fallbackReason: result.fallbackReason, completedAt: new Date().toISOString() },
      });
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Inference test failed without a readable error.';
      if (path !== 'IN_CLOUD') setInitialization(`Initialization/test failed: ${message}`);
      setOutcome({ passed: false, message });
    } finally {
      setBusy(false);
      setProgress(null);
    }
  };

  const appCheckDescription = firebase.appCheckTokenStatus === 'verified'
    ? `Firebase SDK returned a token${firebase.appCheckProvider ? ` using ${firebase.appCheckProvider}` : ''}; AI Logic readiness is checked separately.`
    : firebase.appCheckTokenStatus === 'failed'
      ? `Token verification failed: ${firebase.appCheckTokenError || firebase.appCheckError || 'unknown App Check error'}`
      : firebase.appCheckTokenStatus === 'pending'
        ? 'Token exchange is still pending.'
        : 'No App Check provider is configured for this environment.';

  return <section className="panel ai-diagnostics" aria-labelledby="ai-diagnostics-title">
    <div className="ai-diagnostics-head">
      <div><h3 id="ai-diagnostics-title">Inference diagnostics</h3><p>Tests run only when you press a button. A pass requires a real response and matching Firebase inference source.</p></div>
      <span className={`badge ${firebase.appCheckReady ? 'badge-blue' : 'badge-yellow'}`}>App Check token {firebase.appCheckReady ? 'returned' : firebase.appCheckTokenStatus}</span>
    </div>
    <div className="ai-diagnostics-grid">
      <div className="ai-diagnostic-item"><b>Browser compatibility</b><span>{device?.browserCompatible ? `Supported desktop Chrome ${device.browserVersion}` : 'Not confirmed for Firebase Web on-device inference'}</span></div>
      <div className="ai-diagnostic-item"><b>Chrome Prompt API</b><span>{device?.promptApiAvailable ? 'Present' : 'Unavailable'}</span></div>
      <div className="ai-diagnostic-item"><b>Local model availability</b><span>{device?.modelAvailability ?? (deviceCheckError ? 'Error' : 'Checking…')} — {deviceCheckError || device?.detail || ''}</span></div>
      <div className="ai-diagnostic-item"><b>Model initialization/download</b><span>{progress === null ? initialization : `${initialization} (${Math.round(progress * 100)}%)`}</span></div>
      <div className="ai-diagnostic-item"><b>reCAPTCHA Enterprise build configuration</b><span>{firebase.appCheckEnterpriseSiteKeyConfigured ? 'Public site key is embedded in this build (value hidden).' : 'Missing VITE_RECAPTCHA_ENTERPRISE_SITE_KEY in this build.'}</span></div>
      <div className="ai-diagnostic-item"><b>Cloud preconditions</b><span>{cloudReady ? 'Supported App Check token/provider present. A live request is still required to verify Firebase AI Logic access.' : getFirebaseAICloudReadinessError()}</span></div>
      <div className="ai-diagnostic-item"><b>Selected strategy</b><span>{cloudReady ? 'PREFER_ON_DEVICE; Firebase may use cloud fallback.' : 'ONLY_ON_DEVICE; cloud is blocked until App Check is ready.'}</span></div>
      <div className="ai-diagnostic-item"><b>Latest AI Analyst response</b><span>{latestSource ? `${latestMode ?? 'Mode unavailable'} · ${describeInferenceSource({ source: latestSource, mode: latestMode ?? 'CLOUD_ONLY', fallbackReason: latestFallbackReason || undefined })} · ${latestSuccessAt ? new Date(latestSuccessAt).toLocaleString() : 'time unavailable'}` : 'No verified response in this session'}</span></div>
      {latestFallbackReason && <div className="ai-diagnostic-item"><b>Last fallback reason</b><span>{safeDiagnosticText(latestFallbackReason)}</span></div>}
      <div className="ai-diagnostic-item"><b>Cloud gate</b><span>{appCheckDescription}</span></div>
    </div>
    <div className="ai-diagnostic-actions">
      <button type="button" className="secondary-btn" disabled={!scan || busy || !device?.browserCompatible} onClick={() => void runTest('ON_DEVICE')}>Test on-device · ONLY_ON_DEVICE</button>
      <button type="button" className="secondary-btn" disabled={!scan || busy} onClick={() => void runTest('IN_CLOUD')}>Test cloud · ONLY_IN_CLOUD</button>
      <button type="button" className="secondary-btn" disabled={!scan || busy || !device?.browserCompatible || !cloudReady} onClick={() => void runTest('HYBRID')}>Test hybrid · PREFER_ON_DEVICE</button>
    </div>
    {!scan && <p className="ai-diagnostic-note">Run an assessment first. Diagnostic prompts use only that scan’s real findings and evidence.</p>}
    {outcome && <div className={`ai-diagnostic-outcome ${outcome.passed ? 'passed' : 'failed'}`} role="status" aria-live="polite">
      <b>{outcome.passed ? 'Test passed' : 'Test not passed'}</b><span>{safeDiagnosticText(outcome.message)}</span>
      {!outcome.passed && <span>Error category: {errorCategory(outcome.message)}</span>}
      {outcome.test && <><span>Requested: {outcome.test.path === 'HYBRID' ? 'PREFER_ON_DEVICE' : outcome.test.path === 'ON_DEVICE' ? 'ONLY_ON_DEVICE' : 'ONLY_IN_CLOUD'}</span><span>Actual mode: {outcome.test.mode} · Verified source: {outcome.test.source}</span><span>Completed: {new Date(outcome.test.completedAt).toLocaleString()}</span>{outcome.test.fallbackReason && <span>Fallback evidence: {safeDiagnosticText(outcome.test.fallbackReason)}</span>}<p>Response summary: {safeDiagnosticText(outcome.test.summary)}</p></>}
    </div>}
    <p className="ai-diagnostic-note">The web SDK uses Chrome’s Prompt API for its local model. The runtime does not expose a verifiable Gemini Nano version; this screen will not label it Nano 4.</p>
  </section>;
}
