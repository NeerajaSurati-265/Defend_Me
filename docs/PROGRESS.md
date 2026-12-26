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

## M2: Questions

- [ ] Real provider, token counting, limits, JSON validation
- [ ] Common questions, generation, verification, no repeats
- [ ] Setup form

## M3: Interview

- [ ] Answer, verdict, recommended answer, resume later
- [ ] Interview and feedback screens

## M4: Report

- [ ] Counts, explanations, history, print view

## M5: Memory

- [ ] Gaps, resume bullets, question of the day, 60 draft questions
- [ ] Home page, My Growth

## M6: Communication

- [ ] Voice answers, English and clarity check

## M7: Startup Grill

- [ ] Follow-ups, docs questions, live URL

## M8: Launch

- [ ] Docker, README, deploy steps, demo script, quality scripts
