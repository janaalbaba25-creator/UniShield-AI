import { afterEach, describe, expect, it, vi } from 'vitest';
import { scanSite } from './api';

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
