# Defend It

You built it. Can you defend it?

An AI interviewer that reads your own GitHub project, asks 10 questions about it, and shows you exactly what you can't explain yet.

- **Every project question points to real code.** Plain code checks that the file and lines exist. You see them after you answer.
- **It checks resume lines.** Each line is matched with the code behind it, and you defend the ones that are there.
- **It remembers gaps.** What you couldn't explain comes back in the next interview, in different words, until you give 2 clear answers.

## Run it

You need [uv](https://docs.astral.sh/uv/) and Node 22 or newer. uv installs Python 3.13 by itself and leaves your system Python alone.

```sh
cd frontend && npm ci && npm run build
cd ../backend && uv run python -m app
```

Open http://127.0.0.1:8002.

Or with Docker, which keeps its own separate history in a volume:

```sh
docker compose up --build
```

It starts with a **fake AI**, which is free and needs no key. Its verdicts are made up, a banner says so, and they are saved in a separate database.

To look around with labelled sample interviews: `SAMPLE_DATA=1 uv run python -m app`.

### Use the real AI

Copy `.env.example` to `.env`, set `LLM_PROVIDER=openai_compatible` and add your key. Groq's free plan is the default. OpenRouter, Gemini and Ollama settings are in the same file. Steps for the key are in [docs/TODO_FOR_ME.md](docs/TODO_FOR_ME.md).

### Tests

```sh
cd backend && uv run pytest
cd frontend && npm test && npm run build
```

Tests never use the internet or a real AI.

## How it works

1. **Read:** downloads the public repo as one archive into memory, with size, file and time limits. Nothing is saved to disk as files, and nothing is run.
2. **Filter and mask:** skips dependencies, build output and secret files, then hides keys, emails and phone numbers.
3. **Ask:** the AI writes questions as JSON. Plain code throws away any question whose file, lines or docs quote do not exist.
4. **Judge:** one AI call gives the verdict, a recommended answer and a separate English check.
5. **Report:** plain code counts and compares. The AI only writes explanations, and each one must point to a real answer.
6. **Remember:** gaps are saved and come back.

```
backend/app/   repo, llm, interview, report, memory, growth, docs_source, live, api
frontend/src/  pages, components, styles/tokens.css
eval/          quality scripts and my labels
docs/          decisions, progress, defence questions, deploy and demo notes
```

## Quality

These numbers come only from my own labels, made with the scripts in [eval/](eval/README.md).

| What | Goal | Result |
|---|---|---|
| Questions that are useful | 40 labelled | not measured yet |
| Questions that are correct | 40 labelled | not measured yet |
| Verdicts that match mine | 20 answers | not measured yet |
| Criticisms that match what I said | 5 reports | not measured yet |
| Where it fails | | not measured yet |

The safety checks run with the tests: a repo with a fake secret, a README asking for full marks, and live URLs that point to localhost or private addresses.

## Known limits

- **Do not put it online yet.** There are no access codes, so every visitor would share one history and one AI quota.
- Only public GitHub repos up to 60 MB. Only the 60 most important files are used for questions.
- Masking finds common shapes of keys, emails and phone numbers. It can't recognise names or postal addresses.
- "No code found" for a resume line means it was not in the files that were read.
- Docs questions cover 33 libraries. Others are skipped.
- Voice needs a browser with speech recognition, such as Chrome, Edge or Safari. The browser may send audio to its own service.
- The 60 general questions are drafts until I review them. Until then the app labels them.
