# FocusSetu Arcade — 60–90 second judge demo

**Live app:** https://focussetu.vercel.app  
**Repository:** https://github.com/Devil-Gaming-Studios/FocusSetu

## Before recording

- Sign in to your own demo account off-camera. Do not display passwords, account details, personal notes or other private information. The app currently uses password signup without email-ownership verification.
- Open **Quest Tracker** with an empty quest list (or a dedicated demo account). Check that the shared Sarvam AI status is online. Keep the narration honest if quota or connectivity blocks the live extraction.
- The notes below are fictional. Use a normal screen recording; no fabricated AI output, stats, rankings or screenshots. The suggested timings are narration targets, excluding loading and the real timer wait.

## Demo script

| Time | What to click / show | Suggested narration |
|---|---|---|
| 0–10s | In **Quest briefing**, paste: `Kal raat 11:59 tak DSA graphs practice 90 min, Java notes revise 60 min, aur mini-project proposal 60 min complete karna hai.` Click **Extract quests**. | “FocusSetu turns a messy Hinglish brain dump into structured quests using Sarvam 105B.” |
| 10–24s | Show the actual extracted quest cards and source label. Check/edit estimates and deadlines; results are real model output, not guaranteed exact. | “I can review everything before committing to a plan: descriptions, priorities, deadlines and estimates.” |
| 24–38s | Open a quest’s **Calendar / clock** selector. Pick tomorrow, enable **Set an exact time**, select 11 PM and type minute 59 (or select a dial minute), then **Apply**. | “Deadlines are adjustable with a calendar and clock dial, with explicit IST time.” |
| 38–54s | In **Build your battle plan**, choose a 30-minute daily window (e.g. 18:00 to 18:30), 2-day horizon, 25-minute sessions, then **Start planning**. For a clear overload demo, ensure extracted estimates total more than 60 minutes and at least one pending task is schedulable tomorrow; edit these fields if needed. | “The deterministic planner respects available time and deadlines, and reports unscheduled minutes rather than promising an impossible day.” |
| 54–62s | Show the actual **Pending tasks / Planned focus / Unscheduled** metrics and risk cards. Click **Calendar (.ics)** if at least one block was scheduled. | “Here are the actual capacity warnings and exportable calendar blocks. I can expand the window and replan.” |
| 62–78s | Go to **Focus Timer**, select a real quest, **Start focus**, and **Finish & record** after genuine elapsed time. | “The timer records finished elapsed sessions, not planned minutes. Clearing a real completed quest earns XP; practice quests never count.” |
| 78–90s | Open **Leaderboard** and **Community**. Show the opt-in controls without posting. | “The leaderboard shares only a nickname and selected aggregate progress. Community achievement statuses are optional, and users can delete their own entries. Private quests stay on this browser.” |

## Accuracy checkpoints

- Genuine Sarvam requests send notes to the server-managed Sarvam API; live authenticated extraction was verified. Results may vary and request quotas apply. **Play tutorial (offline)** is a labeled fixture, not an AI result; if AI is unavailable, disclose it and show the tutorial separately.
- A date-only deadline is interpreted as IST end-of-day. The planner schedules earliest deadlines first, uses a 5-minute break between blocks, and returns actual unallocated minutes. The capacity example above is a deliberate planning constraint, not a benchmark.
- Focus minutes only count from finished elapsed timer sessions; whole minutes are displayed, so a sub-minute demo can legitimately show 0m. Use a single real minute if a visible minute is important. XP reflects checked completed quests (+50 each), not elapsed time. Do not mark unfinished work complete or invent a competitive score.
- Supabase Auth and shared Postgres rankings/posts were verified with two synthetic accounts; both test profiles and posts were removed. Public stats are opt-in, self-reported and not verified attention. No email or private task text is published. Native sharing opens the device share sheet or copies text; no automatic external posting.
- Redis read-through caching is implemented and optional; production Redis connectivity has not been verified. The app works against Supabase without Redis. Password recovery UI is deployed with secure server-side PKCE, but delivery and the actual reset-email exchange were not tested; default SMTP is restricted. Email-ownership verification, GitHub OAuth and OTP are currently disabled.

**Evidence:** [Project report](PROJECT_REPORT.md) and [README](README.md). The walkthrough is an instruction script, not a claim that a particular recording or submission has been made.
