# FocusSetu

**From multilingual brain dumps to realistic focus blocks.**

An AI-assisted prototype for the Sarvam Year-End Hackathon — Stop Procrastinating track. FocusSetu transforms informal text in English, Hindi, Hinglish and other Indic languages into user-reviewable tasks. A deterministic planner then allocates sessions inside a real daily focus window, prioritizes deadlines, explicitly exposes capacity shortfalls and lets users export an ICS calendar.

## Arcade mode

Complete quests to earn **50 XP** each. Every 200 XP you level up; progress and badges derive from the current saved task list. Completing, reopening, removing or replacing a quest recalculates XP. There is no invented streak or history. The original pixel-style graphics, high-contrast panels and game-like labels add playful feedback without sound, external fonts or delaying the planner. The reduced-motion setting is respected.

## Quick start

Requires Python 3.10+; no third-party packages.

```bash
python app.py
# Open http://127.0.0.1:8000
```

Sign in or create an account first (email confirmation if enabled). Click **Play tutorial (offline)** to explore the plan without credentials, or extract quests from your notes directly when shared server AI is configured; otherwise use manual quests or the tutorial. The offline fixture is not a live AI response.

To enable shared server AI, set `SARVAM_API_KEY` in your process environment (don't commit secrets). Shells do not automatically load .env.example.

### Demo in 90 seconds
1. Click Play tutorial. Review the four sample tasks and estimates.
2. Set a two-hour daily window and two-day horizon.
3. Build the timeline. Observe capacity warnings and earliest deadlines first.
4. Edit an estimate or mark a task complete, and rebuild.
5. Export .ics, then import into a calendar of your choice.
6. For a live model demonstration on the hosted version, no key is required. Paste: `Kal 7 baje se pehle graphs practice karni hai; Friday 10pm tak proposal submit karo; teammate ko call karna hai.` Review the model's interpretation before generating a schedule.

## Why it matters
Students and working people frequently express obligations as messy notes or messages. Generic chat can make a task list that looks reasonable but is impossible to fit into the available day. FocusSetu splits the problem: Sarvam interprets natural language; a predictable scheduling algorithm enforces the constraints.

## Architecture

- **Capture**: user enters notes; the server supplies its private configured key, and no visitor key is accepted. Python makes an HTTPS POST to `https://api.sarvam.ai/v2/chat/completions`, using `sarvam-105b`, the `api-subscription-key` header, reasoning disabled and strict JSON-schema output. Results are validated for size, task estimates, priority, and ISO-format deadlines.
- **Review**: the browser renders text using DOM text values (not injected HTML), lets the user edit, complete, delete or add tasks, and stores only the reviewable tasks in localStorage.
- **Plan**: earliest deadline first with priority tie-breaks. Each task can be split into focus blocks, with a five-minute gap between sessions. The planner starts at the current time within the daily window, never plans after an explicit deadline, and reports overdue and unallocated minutes instead of promising impossible work. Date-only due dates are interpreted as 23:59 IST. All times are IST.
- **Act**: downloads standards-inspired ICS events with UTC timestamps; import is manual. No implicit calendar or email access.

## Deploy to Vercel

Import this GitHub repository into a Vercel Hobby project. The configuration selects static assets from `static/` and Python file-based functions from `api/`; leave the framework preset as Other. No build command, paid addons or custom domain are required. Add server-only Production `SARVAM_API_KEY` to enable shared AI. The public demo uses a fixture and manual task input. A configured server credential is used automatically and never exposed. Supabase atomically caps shared requests at 30/day globally, 5 per client IP hash/day, and a 20-second per-client gap. With no shared database, the legacy Redis adapter is used only if configured; otherwise the app uses conservative per-instance limits (8 shared attempts per UTC day, 2 per client per UTC day, 20-second gap); these cannot guarantee a global cap across cold starts. Configured Supabase or legacy Redis errors fail closed. Notes are limited to 3,000 characters and output to 1,600 tokens; unsuccessful attempts also count against limits.

## Verification

```bash
python -m unittest discover -s tests -v
node --test tests/game.test.js tests/ui.test.cjs
```

The sample workflow runs offline. Live production smoke test passed: a request containing only `Read Java notes for 10 minutes.` (no visitor key) returned HTTP 200, `sarvam-105b`, and a validated 10-minute task. Health reported shared server AI configured; deployed HTML and JS matched tested source, with no credentials embedded. Production Supabase Auth and shared Postgres verified using two synthetic confirmed accounts: distinct sessions and secure cookies, ranking/XP, post creation, cross-user deletion rejection, account-binding and cross-origin rejection, token refresh, signout and record cleanup. One authenticated Sarvam request succeeded. Redis caching is optional and not yet connected in production. The project uses [Sarvam Chat Completions v2](https://docs.sarvam.ai/api/token-factory/chat-completions).

## Privacy and limitations

Notes are sent to Sarvam only when you click Extract; do not paste sensitive content. The server credential stays in encrypted server-only configuration; no visitor key is accepted. Use localhost or HTTPS if deployed. Shared server key use is bounded by the rate limiter; keep it in the server-only environment and monitor provider credits. Local task records can be removed individually or by clearing site data. The schedule assumes a single repeating daily window in IST; it does not sync external calendars, check existing commitments or perform tasks for you. AI interpretations and estimated effort are suggestions.

## Attribution and submission

This prototype was created with AI coding assistance and prepared for participant review, not represented as unaided personal work. The participant should review the organizer's Discord rules, confirm eligibility and disclosure requirements, test the live integration, and use the official final submission form when it is published. Do not claim that the demo fixture was generated by the model. No actual submission or award claim is implied.

## Shared leaderboard and focus timer
The timer is explicit: select a real quest, start/pause/resume, finish. Only finished elapsed timer sessions contribute to recorded focus minutes. Practice tasks are excluded from XP and rankings. Ranking is self-reported, not validated attention. The leaderboard prefers Supabase Postgres; apply `supabase/migrations/001_focussetu.sql` in a dedicated project and set server-only `SUPABASE_URL`, `SUPABASE_SECRET_KEY` (or legacy `SUPABASE_SERVICE_ROLE_KEY`) in Vercel Production. Do not place these credentials in client-side code. Without a configured database, the UI truthfully reports the shared service unavailable. Publishing sends an opt-in nickname, authenticated account identity and aggregate minutes/completed goals; XP and level are derived by the backend. No task text or Sarvam API key is included. Your account owns public stats and posts across devices; private quests and timer history remain browser-local and are namespaced by account.

Community posts store achievement snapshots and optional status for up to 30 days in the shared Supabase database. Players can delete their own posts or remove all their posted data. Social sharing opens the device share sheet or copies text without posting to a third-party service.

The migration creates four indexed tables with RLS enabled and explicit service-role-only privileges, plus invoker RPCs for snapshots, mutations and atomic AI quota reservation. No user-facing key or direct database access. Redeploy after setting the credentials. The old Redis adapter is retained only as an unconfigured-Supabase transition fallback; no Redis dependency is required in production. The four keyboard-accessible tabs preserve timer and task state across views.


## Sign-in and caching

Production requires server-only `SUPABASE_PUBLISHABLE_KEY` (or `SUPABASE_ANON_KEY`) in addition to `SUPABASE_URL` and the secret database key. Enable email/password Auth and set the Site URL to https://focussetu.vercel.app. Configure a supported SMTP provider for general public confirmation email delivery when the default service is restricted. New accounts can sign in immediately while Confirm email is disabled; passwords go only to Supabase Auth. A same-origin server endpoint handles login, refresh and signout. Access and refresh cookies are HttpOnly, Secure in HTTPS production, SameSite=Lax; tokens are not copied to browser storage. Origin checks protect POST requests; a signed-in account mismatch is rejected. Sensitive writes independently validate the user with Supabase Auth. A bounded 256-entry in-process LRU keeps only token-digest keyed validated user metadata for up to 20 seconds or token expiry on reads; signout evicts the current entry. It never stores a password or raw access/refresh token. The database schema is unchanged: the verified Auth UUID deterministically maps to a server-derived owner digest and public player ID, not a browser-supplied credential.

Optional Redis credentials (`UPSTASH_REDIS_REST_URL` / `UPSTASH_REDIS_REST_TOKEN` or `KV_REST_API_URL` / `KV_REST_API_TOKEN`) enable an eight-second read-through cache of shared leaderboard/feed snapshots, invalidated on mutations. No private notes, emails, passwords, identity metadata or cookies are cached in Redis. Supabase remains authoritative; Redis outages fall back to it. The app keeps authenticated users' local quest lists and timer state separate by account. Older anonymous browser data is not imported automatically to avoid exposing it to another account.

**Live validation:** Production health confirmed Supabase configuration and server-only Sarvam AI. Unauthenticated protected APIs return 401, cross-origin login requests 403. Two QA users signed in, published ranked stats, verified post ownership, removed their data, refreshed and signed out. Temporary account creation was performed administratively without sending email; public confirmation email delivery was not tested and may need a supported SMTP provider.

Confirmation recovery: resend uses Supabase's signup endpoint, a per-instance 60-second cooldown plus Supabase provider limits. The optional code entry flow remains disabled unless the approved email template includes {{ .Token }} and FOCUSSETU_OTP_CONFIRMATION=1. GitHub sign-in uses server-side PKCE with a 10-minute HttpOnly verifier cookie, exact redirect /api/oauth-callback, and no repo scope. Enable FOCUSSETU_GITHUB_OAUTH=1 only after configuring the provider and allowlist.

**Current configuration:** At the owner's request, Supabase Confirm email is disabled temporarily. New accounts use immediate password sign-up. Supabase may mark the email confirmed internally without proof of ownership; email addresses are not verified and are never used for authorization. Access and ownership are tied to the Supabase-authenticated account UUID, password and verified session. If email verification is re-enabled, set FOCUSSETU_REQUIRE_EMAIL_CONFIRMATION=1 and restore the confirmation workflow. GitHub OAuth and OTP remain disabled.

Latest production validation: with Confirm email disabled, a new synthetic account signed up directly, received authenticated session cookies, signed out, signed in again with its password to the same account, and signed out again. Session check returned HTTP 401 after signout. No email was sent, no public profile/post created, and no real account data was changed.

Quest deadlines now offer an accessible retro calendar with month navigation, optional date-only or date+time, and a clock dial for hours/minutes. Daily planner start/end use the same clock. All values are IST; direct keyboard entry remains available, including exact minutes and clearing optional deadlines.

Password recovery: sign-in failures now say incorrect email/password and direct existing players to Forgot password instead of misleading confirmation language when disabled. Signup errors are distinct but do not confirm account existence. Forgot password requests a generic Supabase recovery email with local 60-second cooldown and provider limits. The exact allowlisted callback /api/recovery-callback exchanges the PKCE code server-side using a 15-minute HttpOnly verifier cookie; the separate 10-minute recovery access cookie cannot authorize arcade APIs. The new password is validated and updated through Supabase Auth; recovery session signout is attempted and all cookies cleared. The link must open in the requesting browser. Default Supabase email delivery is restricted; no actual production reset email or real account was tested. A link consumed by email scanning can still require a fresh request.
