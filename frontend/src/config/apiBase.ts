export const PRODUCTION_API_BASE = 'https://unishield-ai-backend-demo.vercel.app';

/** Resolve the API base without allowing a production bundle to target a developer machine. */
export function resolveApiBase(configured: string | undefined, isDevelopment: boolean): string {
  const value = configured?.trim();
  if (!value) {
    if (isDevelopment) return 'http://localhost:8000';
    throw new Error('Assessment API is not configured for this production build.');
  }

  let parsed: URL;
  try {
    parsed = new URL(value);
  } catch {
    throw new Error('Assessment API URL must be an absolute HTTP(S) URL.');
  }
  if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') {
    throw new Error('Assessment API URL must use HTTP or HTTPS.');
  }

  if (isDevelopment) return value.replace(/\/+$/, '');

  if (parsed.origin !== PRODUCTION_API_BASE || !['', '/'].includes(parsed.pathname) || parsed.search || parsed.hash) {
    throw new Error(`Production assessment API must use ${PRODUCTION_API_BASE}.`);
  }
  return PRODUCTION_API_BASE;
}
