# Progress

A new session should read `CLAUDE.md`, then this file, then `docs/DECISIONS.md`. Commit locally, never push.

**After M8** (separate prompt, not started): private access codes, Render's free plan, hosted Turso database.

How to check: `cd backend && uv run pytest`, `cd frontend && npm test && npm run build`, then `cd backend && uv run python -m app` and open http://127.0.0.1:8002.

## M0: Setup (done)

- [x] Settings from the environment, database with migrations, one default owner
- [x] `LLMProvider` interface and fake provider
- [x] Health check and tests
- [x] Design tokens, light and dark themes, app shell

## M1: Repo (done)

- [x] Strict GitHub URL validation
- [x] Limited, in-memory download
- [x] Filter and secret masking
- [x] File map, cached per commit, filtered by owner
- [x] Project screens, checked in a browser at 390 and 1440 px in both themes
- [x] Checked with a real public repo (pallets/itsdangerous)

## M2: Questions (done)

- [x] Real provider for any OpenAI-compatible API, tested with mocked responses only
- [x] Token counting, 7,000-token cap per request, limiter, JSON checks and one repair
- [x] Common questions per role, walkthrough always first
- [x] Generation, verification, unused-question cache, no repeats, plain-code templates as a backup
- [x] Setup form with role and level, background preparing with "continue later"

## M3: Interview (done)

- [x] Answers saved before the AI is called, judged one at a time, safe to retry
- [x] Verdict, reason, source and recommended answer in one AI call
- [x] Interview and feedback screens, drafts kept on reload, Ctrl+Enter to submit
- [x] Full fake-AI interview checked in a browser, including a reload midway

## M4: Report (done)

- [x] Counts from plain code, explanations from one AI call, every quote and criticism checked
- [x] Counts are saved even when the AI limit is reached; explanations can be written later
- [x] Report, history and print view, checked in a browser and as a PDF

## M5: Memory (done)

- [x] Gaps saved, reworded, fixed after 2 clear answers in different interviews, reopened when missed
- [x] Resume lines checked against the code, risky lines in the report
- [x] Question of the day; 60 draft questions marked "not reviewed"
- [x] Home page and My Growth, with first and latest walkthrough side by side
- [x] Labelled sample data (`SAMPLE_DATA=1`) in its own database, used to check the screens

## M6: Communication (done)

- [x] Voice answers with the browser's speech recognition, editable before submitting, typing always available
- [x] English and clarity check in the same AI call, shown apart from the verdict
- [x] Communication area in the report and My Growth, and the one habit to fix first
- [x] 12 frontend tests: feedback, answer box, voice, chart, interview states
- [ ] Not tested: a real microphone. Voice was checked in a browser with a simulated recogniser.

## M7: Startup Grill (done)

- [x] Up to 2 follow-ups at the High level when an answer is vague; feedback waits until they are answered
- [x] Up to 2 docs questions at the High level, from a fixed list of 33 libraries, cached for 30 days
- [x] Live app URL as optional context, with private addresses blocked, including after redirects
- [x] Checked in a browser: a full High interview on a public repo, with real docs pages and the fake AI
- [ ] Not tested: how good real follow-ups and docs questions are. That needs the real AI.

## M8: Launch (prepared, not launched)

- [x] One Docker image: built, started, health check, runs as a normal user, no `.env` inside, history kept after a restart
- [x] README, deploy steps, demo script
- [x] Quality scripts with blank label files
- [x] Accessibility check on 6 pages, both themes, phone and laptop: text contrast, names, focus, no sideways scrolling, no motion when reduced motion is on
- [x] The longest possible answers fit the AI's limit, in English, Hindi and symbols
- [ ] Mine: labels, quality numbers, demo recording, 5 classmates (see `docs/TODO_FOR_ME.md`)
- [ ] Not tested: the real AI. No real call was made while building.
- [ ] Next, on my request: access codes, Render and Turso

