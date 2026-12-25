# FocusSetu Arcade — Project Report

## Problem and solution
Multilingual notes and deadlines frequently produce unrealistic to-do lists. FocusSetu combines Sarvam 105B task extraction with a deterministic IST planner that allocates actual availability, reports capacity constraints, and exports calendar events. The arcade redesign makes completion tangible without conflating scheduled work with completed focus.

## Core features
- Original pixel-style visual language, mission control, editable quest log, battle plan and focus timeline. All rendering uses local CSS/SVG and system fonts; no sound or third-party game IP.
- Capture Hindi, Hinglish and English notes, extract structured tasks using server-configured Sarvam AI when available (private fallback otherwise), review or add manually, and use a clearly labeled offline tutorial.
- Real quests checked complete earn 50 XP; each 200 XP is one level. Reopening/removing quests reduces XP; progress persists with the task list. Practice tasks never count toward XP or the public leaderboard.
- Explicit start/pause/resume/finish timer tied to a real quest. Only finished elapsed sessions count; single session capped at three hours. Recorded seconds persist locally, and aggregate whole minutes can be published. This measures timer elapsed time, not verified attention.
- Deterministic earliest deadline/priority scheduling, five-minute breaks, risk flags, an editable daily focus window and downloadable ICS calendar.
- Opt-in leaderboard sorted by recorded timer minutes, then cleared goals; shows nickname, goals, XP and level. Optional achievement/status snapshots appear in the latest community feed. Delete your own posts, or remove your entry and posts. Share via native device share sheet or copy text; no automatic external posting.

## Technology
- Frontend: HTML, CSS, SVG, vanilla JavaScript; localStorage for task/timer and opaque player credential, no frontend frameworks.
- Backend: Python standard library HTTP application; file-based Vercel Python functions.
- AI: Sarvam 105B Chat Completions v2 with validated structured response. Server-only SARVAM_API_KEY enables AI without user key entry. Redis atomic quotas: 30 attempts/day globally, 5/client/day and 20-second gap. With Redis unconfigured, in-memory fallback caps 8/day per instance and 2/client/day (20-second gap), but cannot guarantee a global budget across serverless instances. Configured Redis failures fail closed. Inputs at most 3,000 characters, max model output 1,600 tokens; attempts count before the model call. Key never exposed or committed.
- Deployment: Vercel static assets and Python functions. Repository https://github.com/Devil-Gaming-Studios/FocusSetu ; production https://focussetu.vercel.app .
- Shared persistence: Upstash Redis REST integration (requires server-only credentials). Leaderboard rank is a sorted set; public stats hash keyed by public ID; feed sorted set indexes posts stored with 30-day expiry; owner sets permit deletion; private credential digest distinguishes ownership from public player ID. A short-lived rate key throttles updates. Feed index bounded to 200 latest records.

## API
GET /api/health; GET /api/demo; POST /api/extract; POST /api/plan. GET /api/leaderboard returns ranked players and recent posts. POST /api/leaderboard supports publish, post, remove, removePost; token must be randomly generated and private, nickname and aggregate values validated. Server derives level and XP, not trusting supplied totals. No fake accounts, sample rankings or fabricated engagement.

## Safety, accessibility, limitations
High-contrast panels, accessible form labels, keyboard controls, reduced-motion CSS, no sound. Uses textContent for user text. Shared stats are opt-in and self-reported, not cheat-proof. Do not put private details in nickname/status; browser ownership credential is never shared in public responses. Deleting data or clearing storage can remove your local progress; remove shared entry before clearing browser data. No automatic social media publication. Shared storage needs `UPSTASH_REDIS_REST_URL` and `UPSTASH_REDIS_REST_TOKEN` or Vercel's `KV_REST_API_URL` / `KV_REST_API_TOKEN` on Vercel; absent credentials, the interface explicitly reports the shared service unavailable. The leaderboard must not be described as live across devices until credentials and real multi-user tests are verified.

## Validation
Test commands: `python -m unittest discover -s tests -v` and `node --test tests/game.test.js tests/ui.test.cjs`. Tests cover scheduler constraints, HTTP paths and mocked Sarvam integration, XP boundaries/practice exclusion, elapsed timer math, and multi-player ordering and post ownership/opt-out with a test backend. Verified live server-managed Sarvam extraction: a request with text only, `Read Java notes for 10 minutes.`, returned HTTP 200 and a validated 10-minute task with source/model `sarvam-105b`. Health confirmed server AI configured. Hosted HTML and JavaScript matched the tested source; the credential is server-only. Local validation passed: 23 Python tests, seven Node game tests and one DOM-level user interaction test (31 total). The DOM harness runs the real frontend scripts with simulated browser primitives and verifies manual quest creation, timer recording, XP, persistence, opted-in publishing without task text, achievement posting, planning, and tutorial exclusion; visual inspection in a full browser was not available at the time. Real shared database behavior still requires confirmed production storage connection and multi-user verification.
