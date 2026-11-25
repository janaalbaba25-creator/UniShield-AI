import { describe, expect, it, vi } from 'vitest';
import { InferenceMode, type AI } from 'firebase/ai';
import { answerScanQuestion, explainScan, type AnalystTestDependencies } from './ai';
import type { Scan } from '../types';

const scan: Scan = {
  id: 'scan-1', target: 'https://example.test', score: 72, status: 'Complete', createdAt: '2026-01-01T00:00:00Z',
  assessmentType: 'public',
  findings: [{ id: 'finding-hsts', title: 'HSTS missing', category: 'HTTPS', description: 'HSTS header missing', evidence: 'Strict-Transport-Security: absent', severity: 'Medium', why: 'Helps browsers enforce HTTPS.', remediation: 'Set a suitable HSTS policy.', confidence: 'High' }],
};
const answer = { summary: 'The scan found one HSTS issue.', priorities: ['Set an HSTS policy.'], beginnerNote: 'HSTS tells browsers to use HTTPS.', evidenceIds: ['finding-hsts'] };
const ai = {} as AI;

function deps(options: { supported?: boolean; initialize?: () => Promise<void>; source?: 'on_device' | 'in_cloud'; text?: string } = {}) {
  const generateContent = vi.fn(async (_prompt: string) => ({ response: { text: () => options.text ?? JSON.stringify(answer), inferenceSource: options.source ?? 'on_device' } }));
  const initializeDeviceModel = vi.fn(options.initialize ?? (() => Promise.resolve()));
  const getModel = vi.fn((_ai: AI, _mode: string) => ({ initializeDeviceModel, generateContent }));
  const runtime: AnalystTestDependencies = { getAI: () => ai, getModel: getModel as AnalystTestDependencies['getModel'], hasDeviceAPI: () => options.supported ?? true };
  return { runtime, getModel, initializeDeviceModel, generateContent };
}

describe('Firebase AI Logic hybrid analyst', () => {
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

  it('uses real question text with cloud-only inference', async () => {
    const d = deps({ source: 'in_cloud' });
    const result = await answerScanQuestion(scan, 'Why does HSTS matter?', d.runtime);
    expect(d.getModel).toHaveBeenCalledWith(ai, InferenceMode.ONLY_IN_CLOUD);
    expect(d.generateContent.mock.calls[0][0]).toContain('Why does HSTS matter?');
    expect(result).toMatchObject({ source: 'IN_CLOUD', mode: 'CLOUD_ONLY' });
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
