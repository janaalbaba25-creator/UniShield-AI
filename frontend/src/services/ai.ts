import { getGenerativeModel, InferenceMode, InferenceSource, SchemaType, type AI } from 'firebase/ai';
import { getFirebaseAI, markFirebaseInferenceVerified } from './firebase';
import type { Scan } from '../types';

export type AnalystAnswer = { summary: string; priorities: string[]; beginnerNote: string; evidenceIds: string[] };
export type ExecutionPath = 'ON_DEVICE' | 'IN_CLOUD';
export type InferenceResult = {
  answer: AnalystAnswer;
  source: ExecutionPath;
  mode: 'HYBRID' | 'CLOUD_ONLY';
  fallbackReason?: string;
};

type ModelResult = { response: { text(): string; inferenceSource?: InferenceSource } };
type ModelLike = {
  initializeDeviceModel(progress?: (value: number) => void): Promise<void>;
  generateContent(prompt: string): Promise<ModelResult>;
};
export type AnalystTestDependencies = { getAI(): AI; getModel(ai: AI, mode: typeof InferenceMode[keyof typeof InferenceMode]): ModelLike; hasDeviceAPI(): boolean };

const outputSchema = {
  type: SchemaType.OBJECT,
  properties: {
    summary: { type: SchemaType.STRING },
    priorities: { type: SchemaType.ARRAY, items: { type: SchemaType.STRING } },
    beginnerNote: { type: SchemaType.STRING },
    evidenceIds: { type: SchemaType.ARRAY, items: { type: SchemaType.STRING } },
  },
  required: ['summary', 'priorities', 'beginnerNote', 'evidenceIds'],
};

const dependencies: AnalystTestDependencies = {
  getAI: getFirebaseAI,
  getModel: (ai, mode) => getGenerativeModel(ai, {
    mode,
    inCloudParams: {
      model: 'gemini-3.5-flash-lite',
      generationConfig: { responseMimeType: 'application/json', responseSchema: outputSchema },
    },
    onDeviceParams: {
      createOptions: {
        expectedInputs: [{ type: 'text', languages: ['en'] }],
        expectedOutputs: [{ type: 'text', languages: ['en'] }],
      },
    },
  }) as unknown as ModelLike,
  hasDeviceAPI: () => typeof window !== 'undefined' && 'LanguageModel' in window,
};

function promptFor(scan: Scan, question?: string): string {
  const evidence = scan.findings.map(({ id, title, category, severity, description, evidence, why, remediation }) => ({
    id, title, category, severity, description, evidence, why, remediation,
  }));
  return [
    'You are UniShield AI Analyst. Explain this passive security assessment using only the supplied scanner findings.',
    'Do not invent vulnerabilities, observations, or evidence. Recommendations must be defensive and based on the findings.',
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
    mode: mode === InferenceMode.ONLY_IN_CLOUD ? 'CLOUD_ONLY' : 'HYBRID',
    ...(fallbackReason ? { fallbackReason } : {}),
  };
}

async function request(scan: Scan, mode: typeof InferenceMode[keyof typeof InferenceMode], deps: AnalystTestDependencies, fallbackReason?: string): Promise<InferenceResult> {
  const model = deps.getModel(deps.getAI(), mode);
  const response = await model.generateContent(promptFor(scan));
  return resultFrom(response, scan, mode, fallbackReason);
}

/** Called directly from a user action. Device initialization starts before this function yields. */
export function explainScan(scan: Scan, onProgress?: (progress: number) => void, deps: AnalystTestDependencies = dependencies): Promise<InferenceResult> {
  const ai = deps.getAI();
  if (!deps.hasDeviceAPI()) return request(scan, InferenceMode.ONLY_IN_CLOUD, { ...deps, getAI: () => ai }, 'On-device Prompt API is unavailable in this browser.');

  const model = deps.getModel(ai, InferenceMode.PREFER_ON_DEVICE);
  let initialization: Promise<void>;
  try {
    initialization = model.initializeDeviceModel(onProgress);
  } catch (error) {
    initialization = Promise.reject(error);
  }
  return initialization.then(async () => {
    let response: ModelResult;
    try {
      response = await model.generateContent(promptFor(scan));
    } catch (error) {
      // SDK 12.19.0 falls back when the device model is unavailable, but a
      // rejected on-device generation call does not itself trigger cloud retry.
      // No source is reported until the separate cloud response confirms it.
      const reason = error instanceof Error ? `On-device inference failed: ${error.message}` : 'On-device inference failed.';
      return request(scan, InferenceMode.ONLY_IN_CLOUD, { ...deps, getAI: () => ai }, reason);
    }
    return resultFrom(response, scan, InferenceMode.PREFER_ON_DEVICE);
  }, async error => {
    // Initialization failures happen before inference. Explicit cloud-only fallback is transparent.
    const reason = error instanceof Error ? error.message : 'On-device model could not be initialized.';
    return request(scan, InferenceMode.ONLY_IN_CLOUD, { ...deps, getAI: () => ai }, reason);
  });
}

/** Free-form questions use a single cloud request and never claim local execution. */
export function answerScanQuestion(scan: Scan, question: string, deps: AnalystTestDependencies = dependencies): Promise<InferenceResult> {
  if (!question.trim()) return Promise.reject(new Error('Enter a question about this assessment.'));
  const model = deps.getModel(deps.getAI(), InferenceMode.ONLY_IN_CLOUD);
  return model.generateContent(promptFor(scan, question)).then(response => {
    if (response.response.inferenceSource !== InferenceSource.IN_CLOUD) throw new Error('Firebase did not confirm cloud inference for this analyst question.');
    const answer = parseAnswer(response.response.text(), scan);
    markFirebaseInferenceVerified(response.response.inferenceSource);
    return { answer, source: 'IN_CLOUD', mode: 'CLOUD_ONLY' };
  });
}

export function checkDeviceModelAvailability(): Promise<string> {
  if (typeof window === 'undefined' || !('LanguageModel' in window)) return Promise.resolve('Unsupported browser: Prompt API is unavailable.');
  const api = (window as unknown as { LanguageModel?: { availability?: () => Promise<string> } }).LanguageModel;
  if (!api?.availability) return Promise.resolve('Prompt API is present; model readiness is not exposed by this browser.');
  return api.availability().catch(() => 'Prompt API availability could not be determined.');
}
