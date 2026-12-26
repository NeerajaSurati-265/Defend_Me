# Decisions

Short records of choices that `CLAUDE.md` left open. Newest milestone last.

## Visual direction: "marked script"

The app should feel like a script that a careful examiner has marked. Cool off-white and ink neutrals, one petrol accent, and a **margin column**: headings, line numbers and references sit beside the work, the way marks sit beside an answer.

- Type: Schibsted Grotesk for everything, JetBrains Mono only for code and paths. Both are self-hosted, so no request goes to a font service.
- Verdicts use a word and a shape as well as colour. The three verdict colours were checked for colour-blind separation and contrast in both themes.
- All values live in `frontend/src/styles/tokens.css`.

## Dependencies

| Package | Why it is needed |
|---|---|
| fastapi, uvicorn | The web API, named in the brief, and the server that runs it |
| httpx | Streaming downloads with size limits, AI calls, and control over which IP address is contacted |
| python-dotenv | Reads `.env` |
| tiktoken | Counts tokens before an AI request is sent |
| pytest | Tests, named in the brief |
| react, react-dom, vite, typescript | Named in the brief |
| react-router | Real URLs for each screen, so reload, back and bookmarks work |
| @fontsource-variable/* | Self-hosted fonts |
| vitest, jsdom, @testing-library/* | Frontend tests |

Not used: an ORM (the SQL is small), a chart library (one simple line chart), a CSS framework (the tokens cover it).

## M0

- **Three separate databases.** Fake AI, real AI and sample data each get their own file. Fake verdicts would otherwise end up in My Growth as if they were real.
- **`db.py` is the only module that imports a database driver**, and a test checks this. The database will be swapped for a hosted one later.
- **Python 3.13 is pinned** in `backend/.python-version` and `pyproject.toml`, and is managed by uv.
- **Tests block all network access**, so a test can never call a real AI or website by accident.
