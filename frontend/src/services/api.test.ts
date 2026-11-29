import { afterEach, describe, expect, it, vi } from 'vitest';
import { PRODUCTION_API_BASE, resolveApiBase } from '../config/apiBase';
import { scanSite } from './api';

describe('API base URL safety', () => {
  it('keeps the local fallback in development only', () => {
    expect(resolveApiBase(undefined, true)).toBe('http://localhost:8000');
    expect(() => resolveApiBase(undefined, false)).toThrow('not configured for this production build');
  });

  it('normalizes an optional trailing slash on the production backend URL', () => {
    expect(resolveApiBase(`${PRODUCTION_API_BASE}/`, false)).toBe(PRODUCTION_API_BASE);
  });

  it.each(['http://localhost:8000', 'http://127.0.0.1:18001', 'https://preview.example.vercel.app'])
    ('rejects non-production endpoints in a production build: %s', value => {
      expect(() => resolveApiBase(value, false)).toThrow('Production assessment API must use');
    });
});

describe('scan API errors', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('surfaces the Backend 429 message and preserves the permission acknowledgement', async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(
      JSON.stringify({ detail: 'Assessment limit reached. Try again in 60 seconds.' }),
      { status: 429, headers: { 'Content-Type': 'application/json' } },
    ));
    vi.stubGlobal('fetch', fetchMock);

    await expect(scanSite('https://example.com', true)).rejects.toThrow(
      'Assessment limit reached. Try again in 60 seconds.',
    );
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({
      target: 'https://example.com',
      authorization_confirmed: true,
    });
  });

  it('reports an unreadable edge/network response without claiming the target failed', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')));

    await expect(scanSite('https://example.com', true)).rejects.toThrow(
      'A network, CORS, or Vercel edge rate limit may be blocking access; this does not show that the target is unavailable.',
    );
  });

  it('handles a non-JSON edge rejection using its actual HTTP status', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('Too Many Requests', { status: 429 })));

    await expect(scanSite('https://example.com', true)).rejects.toThrow(
      'Assessment limit reached. Wait 60 seconds and try again.',
    );
  });
});
