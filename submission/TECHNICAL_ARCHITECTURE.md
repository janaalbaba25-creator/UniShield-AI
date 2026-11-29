# Technical Architecture

```mermaid
flowchart LR
  U[User browser]
  UI[React + TypeScript + Vite]
  API[FastAPI API]
  GUARD[URL/DNS validation, IP pinning, redirect validation]
  SCAN[Passive HTTP/TLS scanner]
  TARGET[Authorized public HTTP(S) target]
  LAB[Loopback-only Security Test Lab]
  AI[Firebase AI Logic Web SDK]
  LOCAL[Chrome Prompt API model]
  CLOUD[Gemini Developer API via Firebase]
  U --> UI
  UI -->|POST /api/scan, explicit acknowledgement| API
  API --> GUARD --> SCAN --> TARGET
  UI -->|developer route, exact local fixture only| API
  API --> LAB
  UI -->|findings-grounded prompt| AI
  AI -->|PREFER_ON_DEVICE / ONLY_ON_DEVICE| LOCAL
  AI -->|ONLY_IN_CLOUD / cloud fallback| CLOUD
  SCAN -->|deterministic findings + evidence| UI
  AI -->|answer + SDK inferenceSource| UI
```

## Components

- **Frontend:** React/TypeScript application, scanner API client, session-scoped assessment state, results/report UI, and AI Analyst diagnostics.
- **Backend:** FastAPI route layer, abuse controls, URL/DNS guard, scanner engine, and local fixture route. Public and developer test routes are distinct.
- **Test Lab:** Separate loopback service with fixed scenarios and actual HTTP/TLS response behavior. It is not an arbitrary private-network scan proxy.
- **Firebase:** Firebase JS SDK 12.19.0, Firebase AI Logic (`firebase/ai`), Gemini Developer API backend, App Check provider integration. Authentication and Firestore persistence are not implemented.
- **Inference:** Analyst prompt receives current scanner findings; returned evidence IDs are checked against the active assessment. UI source labels derive from Firebase's `inferenceSource`.

## Security boundaries

The browser-provided authorization acknowledgement is not user authentication. Scanner safety relies on backend checks: public target validation, DNS/IP validation and pinning, revalidation of every redirect, TLS certificate verification, bounded requests and response size, and restrictions against intrusive scanning. Local fixture access is separately constrained. Do not deploy a public scanner endpoint without reviewing abuse controls and authorization policy.

## Data flow and limitations

Scanner results are deterministic and kept separate from AI explanation. Cloud AI receives finding context through Firebase AI Logic; local-only inference is available only where Chrome and its on-device model support it. Assessment state is in-memory/browser-session state and is not durable. Firebase app configuration in Vite is public client configuration; secrets must not be committed. App Check and AI requests require separate live verification.
