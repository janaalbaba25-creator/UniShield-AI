# Demo Checklist

## Before presenting

- [ ] Confirm the current public frontend URL loads in a clean browser.
- [ ] Confirm the paired backend `/health` route returns HTTP 200.
- [ ] Verify browser-to-backend API/CORS with an authorized scan, not just page load or health.
- [ ] Use only a target the presenter owns or has explicit permission to assess.
- [ ] Confirm consent acknowledgement, safe scanner policy, and no active/exploit testing.
- [ ] Confirm scanner output is live; do not use mocked or previously fabricated data.
- [ ] Decide whether this run is a local Test Lab demo or public target scan.
- [ ] For local Test Lab, start with `.\start-dev.ps1`; stop owned processes with `.\stop-dev.ps1`.
- [ ] Confirm App Check provider, token exchange, AI Logic access and model quota before promising cloud inference.
- [ ] For local inference, check desktop Chrome 139+, Prompt API and model availability; run `ONLY_ON_DEVICE` and show Firebase's returned source.
- [ ] Do not call the local model “Gemini Nano 4”; current web runtime does not verify model identity/version.
- [ ] Keep environment files, API keys, debug tokens, and service-account credentials off screen and out of the recording.
- [ ] Prepare an honest fallback narration if scan, App Check, or model is unavailable.

## During demo

- [ ] Show the actual target and user authorization acknowledgement.
- [ ] Show assessment completion and its observed response evidence.
- [ ] Distinguish scanner findings from AI explanation.
- [ ] Show inference source only when it came from Firebase's response metadata.
- [ ] State session-only storage and missing account/persistent report features.

## After demo

- [ ] Verify the video link, accessibility, captions, and any hackathon submission metadata.
- [ ] Do not publish debug tokens, secrets, user data, or unauthorized target details.
