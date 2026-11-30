import { getGenerativeModel, InferenceMode, InferenceSource, Schema, type AI, type HybridParams } from 'firebase/ai';
import { getFirebaseAI, getFirebaseAICloudReadinessError, isFirebaseAICloudReady, markFirebaseInferenceVerified } from './firebase';
import type { Scan } from '../types';

export type AnalystAnswer = { summary: string; priorities: string[]; beginnerNote: string; evidenceIds: string[] };
export type ExecutionPath = 'ON_DEVICE' | 'IN_CLOUD';
export type InferenceResult = {
  answer: AnalystAnswer;
  source: ExecutionPath;
  mode: 'HYBRID' | 'ON_DEVICE_ONLY' | 'CLOUD_ONLY';
  fallbackReason?: string;
};

export function describeInferenceSource(result: Pick<InferenceResult, 'source' | 'mode' | 'fallbackReason'>): string {
  if (result.source === 'ON_DEVICE') return 'On-device (Firebase confirmed)';
  if (result.mode === 'HYBRID' || result.fallbackReason) {
    return `Cloud fallback (Firebase confirmed)${result.fallbackReason ? `: ${result.fallbackReason}` : ''}`;
  }
  return 'Cloud (Firebase confirmed)';
}
export type LocalModelDiagnostic = {
  browserCompatible: boolean;
  browserVersion: string | null;
  promptApiAvailable: boolean;
  modelAvailability: string;
  detail: string;
};

type ModelResult = { response: { text(): string; inferenceSource?: InferenceSource } };
type ModelLike = {
  initializeDeviceModel(progress?: (value: number) => void): Promise<void>;
  generateContent(prompt: string): Promise<ModelResult>;
};
export type AnalystTestDependencies = {
  getAI(): AI;
  getModel(ai: AI, mode: typeof InferenceMode[keyof typeof InferenceMode]): ModelLike;
  hasDeviceAPI(): boolean;
  isCloudInferenceReady(): boolean;
  cloudReadinessError(): string;
  deviceInitTimeoutMs?: number;
};

export const DEVICE_MODEL_INIT_TIMEOUT_MS = 120_000;

// Firebase's hybrid Web API has two different structured-output settings:
// generationConfig.responseSchema for cloud and promptOptions.responseConstraint
// for Chrome's on-device Prompt API. Keep one SDK Schema definition for both.
const outputSchema = Schema.object({
  properties: {
    summary: Schema.string(),
    priorities: Schema.array({ items: Schema.string() }),
    beginnerNote: Schema.string(),
    evidenceIds: Schema.array({ items: Schema.string() }),
  },
});

export function createAnalystModelParams(mode: HybridParams['mode']): HybridParams {
  return {
    mode,
    inCloudParams: {
      model: 'gemini-3.5-flash-lite',
      generationConfig: { responseMimeType: 'application/json', responseSchema: outputSchema },
    },
    onDeviceParams: {
      // The Prompt API otherwise returns unconstrained text; parseAnswer below
      // intentionally requires the complete schema and validates evidence IDs.
      promptOptions: { responseConstraint: outputSchema },
      createOptions: {
        expectedInputs: [{ type: 'text', languages: ['en'] }],
        expectedOutputs: [{ type: 'text', languages: ['en'] }],
      },
    },
  };
}

const dependencies: AnalystTestDependencies = {
  // Firebase AI Logic can be initialized for local-only inference without an
  // App Check token. Cloud calls are separately guarded below.
  getAI: () => getFirebaseAI(false),
  getModel: (ai, mode) => getGenerativeModel(ai, createAnalystModelParams(mode)) as unknown as ModelLike,
  hasDeviceAPI: () => getBrowserCompatibility().browserCompatible
    && typeof window !== 'undefined' && 'LanguageModel' in window,
  isCloudInferenceReady: isFirebaseAICloudReady,
  cloudReadinessError: () => getFirebaseAICloudReadinessError() ?? 'Firebase AI Logic cloud inference is unavailable.',
};

const onDeviceCreateOptions = {
  expectedInputs: [{ type: 'text', languages: ['en'] }],
  expectedOutputs: [{ type: 'text', languages: ['en'] }],
};

function getBrowserCompatibility(): Pick<LocalModelDiagnostic, 'browserCompatible' | 'browserVersion' | 'promptApiAvailable'> {
  if (typeof window === 'undefined' || typeof navigator === 'undefined') {
    return { browserCompatible: false, browserVersion: null, promptApiAvailable: false };
  }
  const match = navigator.userAgent.match(/Chrome\/(\d+)/);
  const browserVersion = match?.[1] ?? null;
  const desktopChrome = Boolean(match) && Number(browserVersion) >= 139
    && !/Edg|OPR|CriOS|Android|iPhone|iPad|Mobile/i.test(navigator.userAgent);
  return {
    browserCompatible: desktopChrome && 'LanguageModel' in window,
    browserVersion,
    promptApiAvailable: 'LanguageModel' in window,
  };
}

/** Reads Prompt API/model readiness without downloading the model or sending a prompt. */
export async function inspectLocalModelAvailability(): Promise<LocalModelDiagnostic> {
  const compatibility = getBrowserCompatibility();
  if (!compatibility.browserCompatible) {
    return {
      ...compatibility,
      modelAvailability: 'unavailable',
      detail: compatibility.promptApiAvailable
        ? 'The browser does not meet Firebase Web hybrid support (desktop Chrome 139+).'
        : 'Desktop Chrome 139+ with the Chrome Prompt API is required.',
    };
  }
  const languageModel = (window as Window & { LanguageModel?: { availability?: (options?: unknown) => Promise<string> } }).LanguageModel;
  if (!languageModel?.availability) {
    return { ...compatibility, modelAvailability: 'unknown', detail: 'Prompt API is present, but model readiness cannot be queried.' };
  }
  try {
    const modelAvailability = await languageModel.availability(onDeviceCreateOptions);
    return {
      ...compatibility,
      modelAvailability,
      detail: modelAvailability === 'available'
        ? 'The browser reports the local model as available.'
        : `The browser reports local model status: ${modelAvailability}.`,
    };
  } catch (error) {
    return {
      ...compatibility,
      modelAvailability: 'error',
      detail: error instanceof Error ? error.message : 'Chrome could not determine local model availability.',
    };
  }
}

function promptFor(scan: Scan, question?: string): string {
  const evidence = scan.findings.map(({ id, title, category, severity, description, evidence, why, remediation }) => ({
    id, title, category, severity, description, evidence, why, remediation,
  }));
  return [
    'You are UniShield AI Analyst. Explain this passive security assessment using only the supplied scanner findings.',
    'Do not invent vulnerabilities, observations, or evidence. Recommendations must be defensive and based on the findings.',
    'Do not claim the target is secure or vulnerable beyond the supplied evidence. A missing finding does not prove safety, and a scanner observation is not proof of exploitability.',
    'Return JSON with summary, priorities (strings), beginnerNote, and evidenceIds (only supplied finding IDs you actually use).',
    `Assessment: ${JSON.stringify({ target: scan.target, score: scan.score, status: scan.status, findings: evidence })}`,
    question ? `User question: ${JSON.stringify(question)}` : 'Provide a concise overall assessment summary.',
  ].join('\n');
}

function parseAnswer(text: string, scan: Scan): AnalystAnswer {
  let value: unknown;
  try { value = JSON.parse(text); } catch { throw new Error('Firebase returned an invalid structured AI response.'); }
  if (!value || typeof value !== 'object') throw new Error('Firebase returned an invalid structured AI response.');
  const result = value as Record<string, unknown>;
  if (typeof result.summary !== 'string' || !Array.isArray(result.priorities) || !result.priorities.every(x => typeof x === 'string')
      || typeof result.beginnerNote !== 'string' || !Array.isArray(result.evidenceIds)
      || !result.evidenceIds.every(x => typeof x === 'string')) {
    throw new Error('Firebase returned an incomplete structured AI response.');
  }
  const validIds = new Set(scan.findings.map(f => f.id));
  if (!(result.evidenceIds as string[]).every(id => validIds.has(id))) {
    throw new Error('The AI response referenced scanner evidence that is not present in this assessment.');
  }
  return result as AnalystAnswer;
}

function resultFrom(response: ModelResult, scan: Scan, mode: typeof InferenceMode[keyof typeof InferenceMode], fallbackReason?: string): InferenceResult {
  const source = response.response.inferenceSource;
  if (source !== InferenceSource.ON_DEVICE && source !== InferenceSource.IN_CLOUD) throw new Error('Firebase did not return a verified inference source.');
  const answer = parseAnswer(response.response.text(), scan);
  markFirebaseInferenceVerified(source);
  return {
    answer,
    source: source === InferenceSource.ON_DEVICE ? 'ON_DEVICE' : 'IN_CLOUD',
    mode: mode === InferenceMode.ONLY_IN_CLOUD
      ? 'CLOUD_ONLY'
      : mode === InferenceMode.ONLY_ON_DEVICE ? 'ON_DEVICE_ONLY' : 'HYBRID',
    ...(fallbackReason ? { fallbackReason } : {}),
  };
}

async function request(scan: Scan, mode: typeof InferenceMode[keyof typeof InferenceMode], deps: AnalystTestDependencies, fallbackReason?: string): Promise<InferenceResult> {
  if ((mode === InferenceMode.ONLY_IN_CLOUD || mode === InferenceMode.PREFER_ON_DEVICE) && !deps.isCloudInferenceReady()) {
    throw new Error(deps.cloudReadinessError());
  }
  const model = deps.getModel(deps.getAI(), mode);
  const response = await model.generateContent(promptFor(scan));
  return resultFrom(response, scan, mode, fallbackReason);
}

async function initializeDeviceModel(model: ModelLike, onProgress: ((progress: number) => void) | undefined, timeoutMs = DEVICE_MODEL_INIT_TIMEOUT_MS): Promise<void> {
  let timer: ReturnType<typeof setTimeout> | undefined;
  try {
    await Promise.race([
      model.initializeDeviceModel(onProgress),
      new Promise<never>((_, reject) => {
        timer = setTimeout(() => reject(new Error(`On-device model initialization timed out after ${Math.round(timeoutMs / 1000)} seconds.`)), timeoutMs);
      }),
    ]);
  } finally {
    if (timer !== undefined) clearTimeout(timer);
  }
}

/** Called directly from a user action. Device initialization starts before this function yields. */
export function explainScan(scan: Scan, onProgress?: (progress: number) => void, deps: AnalystTestDependencies = dependencies): Promise<InferenceResult> {
  const ai = deps.getAI();
  const cloudReady = deps.isCloudInferenceReady();
  if (!deps.hasDeviceAPI()) {
    if (!cloudReady) return Promise.reject(new Error(`On-device inference is unavailable here. ${deps.cloudReadinessError()}`));
    return request(scan, InferenceMode.ONLY_IN_CLOUD, { ...deps, getAI: () => ai }, 'On-device Prompt API is unavailable in this browser.');
  }

  const mode = cloudReady ? InferenceMode.PREFER_ON_DEVICE : InferenceMode.ONLY_ON_DEVICE;
  const model = deps.getModel(ai, mode);
  return initializeDeviceModel(model, onProgress, deps.deviceInitTimeoutMs).then(async () => {
    let response: ModelResult;
    try {
      response = await model.generateContent(promptFor(scan));
    } catch (error) {
      // SDK 12.19.0 falls back when the device model is unavailable, but a
      // rejected on-device generation call does not itself trigger cloud retry.
      // No source is reported until the separate cloud response confirms it.
      const reason = error instanceof Error ? `On-device inference failed: ${error.message}` : 'On-device inference failed.';
      if (!cloudReady) throw new Error(`${reason} ${deps.cloudReadinessError()}`);
      return request(scan, InferenceMode.ONLY_IN_CLOUD, { ...deps, getAI: () => ai }, reason);
    }
    return resultFrom(response, scan, mode,
      mode === InferenceMode.PREFER_ON_DEVICE && response.response.inferenceSource === InferenceSource.IN_CLOUD
        ? 'Firebase AI Logic confirmed that this response used its cloud fallback.' : undefined);
  }, async error => {
    // Initialization failures happen before inference. Explicit cloud-only fallback is transparent.
    const reason = error instanceof Error ? error.message : 'On-device model could not be initialized.';
    if (!cloudReady) throw new Error(`On-device model could not be initialized: ${reason}. ${deps.cloudReadinessError()}`);
    return request(scan, InferenceMode.ONLY_IN_CLOUD, { ...deps, getAI: () => ai }, reason);
  });
}

/** Runs a user-initiated diagnostic against real scan evidence. Strict modes require the matching source; HYBRID exercises the Analyst's preferred path and returns only a Firebase-confirmed source. */
export async function testInferencePath(
  scan: Scan,
  path: 'ON_DEVICE' | 'IN_CLOUD' | 'HYBRID',
  onProgress?: (progress: number) => void,
  deps: AnalystTestDependencies = dependencies,
): Promise<InferenceResult> {
  if (path === 'HYBRID') {
    if (!deps.hasDeviceAPI()) {
      throw new Error('Hybrid test unavailable: desktop Chrome 139+ and the Chrome Prompt API are required for the preferred on-device path.');
    }
    if (!deps.isCloudInferenceReady()) {
      throw new Error(`Hybrid test blocked because its cloud fallback is unavailable: ${deps.cloudReadinessError()}`);
    }
    // Exercise the same user-initiated PREFER_ON_DEVICE path used by AI Analyst.
    // explainScan only returns after Firebase confirms the response source.
    return explainScan(scan, onProgress, deps);
  }
  const mode = path === 'ON_DEVICE' ? InferenceMode.ONLY_ON_DEVICE : InferenceMode.ONLY_IN_CLOUD;
  if (path === 'IN_CLOUD' && !deps.isCloudInferenceReady()) {
    throw new Error(`Cloud test blocked: ${deps.cloudReadinessError()}`);
  }
  if (path === 'ON_DEVICE' && !deps.hasDeviceAPI()) {
    throw new Error('On-device test unavailable: desktop Chrome 139+ and the Chrome Prompt API are required.');
  }
  const model = deps.getModel(deps.getAI(), mode);
  if (path === 'ON_DEVICE') await initializeDeviceModel(model, onProgress, deps.deviceInitTimeoutMs);
  const prompt = promptFor(scan, 'Provide a brief diagnostic explanation using only the supplied scanner findings. If the findings do not support a conclusion, say so.');
  const response = await model.generateContent(prompt);
  const result = resultFrom(response, scan, mode);
  const expectedSource = path === 'ON_DEVICE' ? 'ON_DEVICE' : 'IN_CLOUD';
  if (result.source !== expectedSource) {
    throw new Error(`The SDK reported ${result.source} for the ${path} test; the test is not counted as passed.`);
  }
  return result;
}

/** Free-form questions use a single cloud request and never claim local execution. */
export function answerScanQuestion(scan: Scan, question: string, deps: AnalystTestDependencies = dependencies): Promise<InferenceResult> {
  if (!question.trim()) return Promise.reject(new Error('Enter a question about this assessment.'));
  if (!deps.isCloudInferenceReady()) {
    return Promise.reject(new Error(deps.cloudReadinessError()));
  }
  const model = deps.getModel(deps.getAI(), InferenceMode.ONLY_IN_CLOUD);
  return model.generateContent(promptFor(scan, question)).then(response => {
    if (response.response.inferenceSource !== InferenceSource.IN_CLOUD) throw new Error('Firebase did not confirm cloud inference for this analyst question.');
    const answer = parseAnswer(response.response.text(), scan);
    markFirebaseInferenceVerified(response.response.inferenceSource);
    return { answer, source: 'IN_CLOUD', mode: 'CLOUD_ONLY' };
  });
}

export function checkDeviceModelAvailability(): Promise<string> {
  return inspectLocalModelAvailability().then(status => status.detail);
}
