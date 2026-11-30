import { describe, expect, it, vi } from 'vitest';
import { InferenceMode, type AI } from 'firebase/ai';
import { answerScanQuestion, createAnalystModelParams, describeInferenceSource, explainScan, testInferencePath, type AnalystTestDependencies } from './ai';
import type { Scan } from '../types';

const scan: Scan = {
  id: 'scan-1', target: 'https://example.test', score: 72, status: 'Complete', createdAt: '2026-01-01T00:00:00Z',
  assessmentType: 'public',
  findings: [{ id: 'finding-hsts', title: 'HSTS missing', category: 'HTTPS', description: 'HSTS header missing', evidence: 'Strict-Transport-Security: absent', severity: 'Medium', why: 'Helps browsers enforce HTTPS.', remediation: 'Set a suitable HSTS policy.', confidence: 'High' }],
};
const answer = { summary: 'The scan found one HSTS issue.', priorities: ['Set an HSTS policy.'], beginnerNote: 'HSTS tells browsers to use HTTPS.', evidenceIds: ['finding-hsts'] };
const ai = {} as AI;

function deps(options: { supported?: boolean; appCheckReady?: boolean; cloudReady?: boolean; initialize?: () => Promise<void>; source?: 'on_device' | 'in_cloud'; text?: string } = {}) {
  const generateContent = vi.fn(async (_prompt: string) => ({ response: { text: () => options.text ?? JSON.stringify(answer), inferenceSource: options.source ?? 'on_device' } }));
  const initializeDeviceModel = vi.fn(options.initialize ?? (() => Promise.resolve()));
  const getModel = vi.fn((_ai: AI, _mode: string) => ({ initializeDeviceModel, generateContent }));
  const runtime: AnalystTestDependencies = {
    getAI: () => ai,
    getModel: getModel as AnalystTestDependencies['getModel'],
    hasDeviceAPI: () => options.supported ?? true,
    isCloudInferenceReady: () => options.cloudReady ?? options.appCheckReady ?? true,
    cloudReadinessError: () => options.cloudReady === false ? 'reCAPTCHA Enterprise App Check is required.' : 'App Check is not ready.',
    deviceInitTimeoutMs: 10,
  };
  return { runtime, getModel, initializeDeviceModel, generateContent };
}

describe('Firebase AI Logic hybrid analyst', () => {
  it('applies the shared strict response schema to both cloud and Prompt API inference', () => {
    const params = createAnalystModelParams(InferenceMode.PREFER_ON_DEVICE);
    const cloudSchema = params.inCloudParams?.generationConfig?.responseSchema;
    const deviceSchema = params.onDeviceParams?.promptOptions?.responseConstraint;

    expect(params.inCloudParams?.generationConfig?.responseMimeType).toBe('application/json');
    expect(cloudSchema).toBeDefined();
    expect(deviceSchema).toBe(cloudSchema);
    expect(params.onDeviceParams?.createOptions?.expectedOutputs).toEqual([{ type: 'text', languages: ['en'] }]);
  });

  it('labels the source from verified execution metadata, including local-only mode', () => {
    expect(describeInferenceSource({ source: 'ON_DEVICE', mode: 'ON_DEVICE_ONLY' })).toBe('On-device (Firebase confirmed)');
    expect(describeInferenceSource({ source: 'IN_CLOUD', mode: 'CLOUD_ONLY' })).toBe('Cloud (Firebase confirmed)');
    expect(describeInferenceSource({ source: 'IN_CLOUD', mode: 'HYBRID', fallbackReason: 'local model unavailable' })).toBe('Cloud fallback (Firebase confirmed): local model unavailable');
  });
  it('uses initialized on-device inference and reports Firebase source', async () => {
    const d = deps({ source: 'on_device' });
    const result = await explainScan(scan, undefined, d.runtime);
    expect(d.initializeDeviceModel).toHaveBeenCalledOnce();
    expect(d.getModel).toHaveBeenCalledWith(ai, InferenceMode.PREFER_ON_DEVICE);
    expect(result).toMatchObject({ source: 'ON_DEVICE', mode: 'HYBRID', answer });
  });

  it('uses cloud only when Prompt API is unsupported', async () => {
    const d = deps({ supported: false, source: 'in_cloud' });
    const result = await explainScan(scan, undefined, d.runtime);
    expect(d.getModel).toHaveBeenCalledWith(ai, InferenceMode.ONLY_IN_CLOUD);
    expect(d.initializeDeviceModel).not.toHaveBeenCalled();
    expect(result).toMatchObject({ source: 'IN_CLOUD', mode: 'CLOUD_ONLY', fallbackReason: expect.stringContaining('unavailable') });
  });

  it('reports Firebase cloud fallback when hybrid preference returns an in-cloud result', async () => {
    const d = deps({ source: 'in_cloud' });
    const result = await explainScan(scan, undefined, d.runtime);
    expect(d.getModel).toHaveBeenCalledOnce();
    expect(d.getModel).toHaveBeenCalledWith(ai, InferenceMode.PREFER_ON_DEVICE);
    expect(result).toMatchObject({ source: 'IN_CLOUD', mode: 'HYBRID' });
  });

  it('falls back to explicit cloud inference if local model initialization fails', async () => {
    const d = deps({ initialize: () => Promise.reject(new Error('local model download unavailable')), source: 'in_cloud' });
    const result = await explainScan(scan, undefined, d.runtime);
    expect(d.getModel).toHaveBeenNthCalledWith(1, ai, InferenceMode.PREFER_ON_DEVICE);
    expect(d.getModel).toHaveBeenNthCalledWith(2, ai, InferenceMode.ONLY_IN_CLOUD);
    expect(result).toMatchObject({ source: 'IN_CLOUD', mode: 'CLOUD_ONLY', fallbackReason: 'local model download unavailable' });
  });

  it('falls back explicitly when on-device generation fails after initialization', async () => {
    const d = deps({ source: 'in_cloud' });
    d.generateContent.mockRejectedValueOnce(new Error('local inference failed'));

    const result = await explainScan(scan, undefined, d.runtime);

    expect(d.getModel).toHaveBeenNthCalledWith(1, ai, InferenceMode.PREFER_ON_DEVICE);
    expect(d.getModel).toHaveBeenNthCalledWith(2, ai, InferenceMode.ONLY_IN_CLOUD);
    expect(result).toMatchObject({
      source: 'IN_CLOUD',
      mode: 'CLOUD_ONLY',
      fallbackReason: 'On-device inference failed: local inference failed',
    });
  });

  it('falls back to cloud after a bounded local model initialization timeout', async () => {
    const d = deps({ initialize: () => new Promise<void>(() => {}), source: 'in_cloud' });
    const result = await explainScan(scan, undefined, d.runtime);
    expect(d.getModel).toHaveBeenNthCalledWith(1, ai, InferenceMode.PREFER_ON_DEVICE);
    expect(d.getModel).toHaveBeenNthCalledWith(2, ai, InferenceMode.ONLY_IN_CLOUD);
    expect(result.source).toBe('IN_CLOUD');
    expect(result.fallbackReason).toContain('timed out');
  });

  it('keeps an ONLY_ON_DEVICE test strict when initialization times out', async () => {
    const d = deps({ initialize: () => new Promise<void>(() => {}) });
    await expect(testInferencePath(scan, 'ON_DEVICE', undefined, d.runtime)).rejects.toThrow('timed out');
    expect(d.getModel).toHaveBeenCalledWith(ai, InferenceMode.ONLY_ON_DEVICE);
    expect(d.generateContent).not.toHaveBeenCalled();
  });

  it('uses real question text with cloud-only inference', async () => {
    const d = deps({ source: 'in_cloud' });
    const result = await answerScanQuestion(scan, 'Why does HSTS matter?', d.runtime);
    expect(d.getModel).toHaveBeenCalledWith(ai, InferenceMode.ONLY_IN_CLOUD);
    expect(d.generateContent.mock.calls[0][0]).toContain('Why does HSTS matter?');
    expect(result).toMatchObject({ source: 'IN_CLOUD', mode: 'CLOUD_ONLY' });
  });

  it('runs the on-device diagnostic in ONLY_ON_DEVICE mode and verifies the response source', async () => {
    const d = deps({ source: 'on_device' });
    const result = await testInferencePath(scan, 'ON_DEVICE', undefined, d.runtime);

    expect(d.getModel).toHaveBeenCalledWith(ai, InferenceMode.ONLY_ON_DEVICE);
    expect(d.initializeDeviceModel).toHaveBeenCalledOnce();
    expect(result).toMatchObject({ source: 'ON_DEVICE', mode: 'ON_DEVICE_ONLY', answer });
  });

  it('parses a schema-valid local response without changing its Firebase-confirmed source', async () => {
    const d = deps({ source: 'on_device', text: JSON.stringify(answer) });
    const result = await testInferencePath(scan, 'ON_DEVICE', undefined, d.runtime);
    expect(result).toMatchObject({ source: 'ON_DEVICE', mode: 'ON_DEVICE_ONLY', answer });
  });

  it('runs the cloud diagnostic in ONLY_IN_CLOUD mode and verifies the response source', async () => {
    const d = deps({ source: 'in_cloud' });
    const result = await testInferencePath(scan, 'IN_CLOUD', undefined, d.runtime);

    expect(d.getModel).toHaveBeenCalledWith(ai, InferenceMode.ONLY_IN_CLOUD);
    expect(d.initializeDeviceModel).not.toHaveBeenCalled();
    expect(result).toMatchObject({ source: 'IN_CLOUD', mode: 'CLOUD_ONLY', answer });
  });

  it('parses a schema-valid cloud response and preserves IN_CLOUD metadata', async () => {
    const d = deps({ source: 'in_cloud', text: JSON.stringify(answer) });
    const result = await testInferencePath(scan, 'IN_CLOUD', undefined, d.runtime);
    expect(result).toMatchObject({ source: 'IN_CLOUD', mode: 'CLOUD_ONLY', answer });
  });

  it('selects the Analyst hybrid strategy as PREFER_ON_DEVICE and reports the verified local source', async () => {
    const d = deps({ source: 'on_device' });
    const result = await testInferencePath(scan, 'HYBRID', undefined, d.runtime);

    expect(d.getModel).toHaveBeenCalledWith(ai, InferenceMode.PREFER_ON_DEVICE);
    expect(d.initializeDeviceModel).toHaveBeenCalledOnce();
    expect(result).toMatchObject({ source: 'ON_DEVICE', mode: 'HYBRID', answer });
  });

  it('labels a preferred-mode cloud response as Firebase-confirmed fallback', async () => {
    const d = deps({ source: 'in_cloud' });
    const result = await testInferencePath(scan, 'HYBRID', undefined, d.runtime);

    expect(d.getModel).toHaveBeenCalledWith(ai, InferenceMode.PREFER_ON_DEVICE);
    expect(result).toMatchObject({
      source: 'IN_CLOUD',
      mode: 'HYBRID',
      fallbackReason: 'Firebase AI Logic confirmed that this response used its cloud fallback.',
    });
  });

  it('does not accept malformed output from the local path as a successful inference or relabel its source', async () => {
    const d = deps({ source: 'on_device', text: 'plain unconstrained output' });
    await expect(testInferencePath(scan, 'ON_DEVICE', undefined, d.runtime)).rejects.toThrow('invalid structured AI response');
    expect(d.generateContent).toHaveBeenCalledOnce();
  });

  it('blocks the hybrid diagnostic when the cloud fallback gate is not ready', async () => {
    const d = deps({ cloudReady: false, source: 'on_device' });
    await expect(testInferencePath(scan, 'HYBRID', undefined, d.runtime)).rejects.toThrow('cloud fallback is unavailable');
    expect(d.getModel).not.toHaveBeenCalled();
    expect(d.generateContent).not.toHaveBeenCalled();
  });

  it('does not issue a cloud diagnostic request unless App Check is ready', async () => {
    const d = deps({ appCheckReady: false, source: 'in_cloud' });
    await expect(testInferencePath(scan, 'IN_CLOUD', undefined, d.runtime)).rejects.toThrow('App Check');
    expect(d.getModel).not.toHaveBeenCalled();
    expect(d.generateContent).not.toHaveBeenCalled();
  });

  it('does not treat a reCAPTCHA v3 token as Firebase AI Logic cloud readiness', async () => {
    const d = deps({ appCheckReady: true, cloudReady: false, source: 'in_cloud' });
    await expect(testInferencePath(scan, 'IN_CLOUD', undefined, d.runtime)).rejects.toThrow('reCAPTCHA Enterprise');
    expect(d.getModel).not.toHaveBeenCalled();
    expect(d.generateContent).not.toHaveBeenCalled();
  });

  it('blocks free-form cloud questions before sending them when App Check is not ready', async () => {
    const d = deps({ appCheckReady: false, source: 'in_cloud' });
    await expect(answerScanQuestion(scan, 'Explain this finding', d.runtime)).rejects.toThrow('App Check');
    expect(d.getModel).not.toHaveBeenCalled();
    expect(d.generateContent).not.toHaveBeenCalled();
  });

  it('does not count a cloud source as a successful on-device diagnostic', async () => {
    const d = deps({ source: 'in_cloud' });
    await expect(testInferencePath(scan, 'ON_DEVICE', undefined, d.runtime)).rejects.toThrow('test is not counted as passed');
    expect(d.getModel).toHaveBeenCalledWith(ai, InferenceMode.ONLY_ON_DEVICE);
  });

  it('rejects unconfirmed execution source and malformed evidence references', async () => {
    const unknown = deps();
    unknown.generateContent.mockResolvedValue({ response: { text: () => JSON.stringify(answer), inferenceSource: undefined as never } });
    await expect(explainScan(scan, undefined, unknown.runtime)).rejects.toThrow('verified inference source');

    const fabricated = deps({ text: JSON.stringify({ ...answer, evidenceIds: ['not-in-this-scan'] }) });
    await expect(explainScan(scan, undefined, fabricated.runtime)).rejects.toThrow('not present in this assessment');
  });

  it('rejects AI responses that are not valid structured output', async () => {
    const d = deps({ text: 'not JSON' });
    await expect(explainScan(scan, undefined, d.runtime)).rejects.toThrow('invalid structured AI response');
  });
});
