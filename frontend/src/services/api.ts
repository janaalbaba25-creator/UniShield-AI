import type { Scan } from '../types';

const base = import.meta.env.VITE_API_URL ?? 'http://localhost:8000';

async function postJson<T>(path: string, body: unknown, fallbackMessage: string): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${base}${path}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
  } catch (error) {
    if (error instanceof TypeError) {
      throw new Error(
        'Could not read a response from the assessment API. A network, CORS, or Vercel edge rate limit may be blocking access; this does not show that the target is unavailable.',
      );
    }
    throw error;
  }

  let data: { detail?: unknown } | null = null;
  try {
    data = await response.json() as { detail?: unknown };
  } catch {
    // Edge-generated errors may not use the API's JSON response format.
  }

  if (!response.ok) {
    const detail = typeof data?.detail === 'string' ? data.detail : null;
    const statusMessage = response.status === 429
      ? 'Assessment limit reached. Wait 60 seconds and try again.'
      : `Assessment API returned HTTP ${response.status}.`;
    throw new Error(detail ?? (data ? fallbackMessage : statusMessage));
  }

  if (!data) throw new Error(fallbackMessage);
  return data as T;
}

export async function scanSite(target: string, authorizationConfirmed: boolean): Promise<Scan> {
  return postJson<Scan>('/api/scan', {
    target,
    authorization_confirmed: authorizationConfirmed,
  }, 'Assessment failed.');
}

export type LocalScenario = 'https_tls' | 'headers' | 'headers_missing' | 'cookies_missing' | 'cookies_secure' | 'redirect_to_https' | 'redirect_loop';

export async function scanLocalFixture(scenario: LocalScenario): Promise<Scan> {
  return postJson<Scan>('/api/test-scan', { scenario }, 'Local fixture test failed.');
}

export async function scanLocalTestTarget(target: string): Promise<Scan> {
  return postJson<Scan>('/api/test-target-scan', { target }, 'Dedicated local test website assessment failed.');
}
