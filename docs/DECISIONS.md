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

## M1

- **Archive instead of `git clone`.** The app streams GitHub's `.tar.gz` and reads it in memory. There is no copy to delete, no Git hooks or links to worry about, and limits apply while the download runs. The commit id comes from the archive's first header, so an unchanged repo stops after the first few kilobytes.
- **Masked text of up to 60 important files is saved** in `project_files`. It is needed to check line numbers, show code beside answers, and make questions in later interviews without downloading again. The original text is never saved.
- **One project per owner and repo.** A new commit updates the same project, so gaps and growth survive pushes.
- **Notebooks (`.ipynb`) are skipped.** Their line numbers would not match what GitHub shows.
- **`migrations` folders are skipped** because they are usually generated.
- **Masking finds common shapes** of keys, emails and phone numbers, and values with names such as `password`. It cannot recognise people's names or postal addresses.
- **The setup screen has two steps:** choose the repo, then choose the interview on the project page. The file map is visible before starting.

## M2

- **The cap is 7,000 tokens per request**, not 8,000. It covers the prompt, the schema, reasoning and the longest possible answer. Groq's docs do not say whether reasoning counts towards the output maximum, so it is assumed to.
- **`tiktoken` with the `o200k_base` vocabulary** does the counting, because GPT-OSS uses that family. It downloads its vocabulary once. If that fails, a deliberately high guess is used. Other models count differently, and the 1,000-token margin covers that.
- **Limits are a log in the database**, so a restart does not forget what was already used. The daily window is the last 24 hours, which is stricter than a calendar day.
- **Data blocks end with a random mark**, so text in a repo cannot pretend to close its block and add instructions.
- **READMEs are never used for questions.** They are claims about the code, not the code, and are the easiest place for tricks.
- **What counts as a repeat:** very similar meaningful words, or overlapping lines with a similar topic. Questions that name different code in backticks are different. This is plain code and can miss a clever rewording.
- **Only answered questions count as asked.** A question in an interview I left can appear again.
- **Unused questions** are saved per commit, role and level. If a limit stops the work halfway, finished calls are kept.
- **Common questions are hand-written:** 14 shared and 6 per role. When a project has used them all, the AI writes new ones.
- **When the AI gives too few good questions**, templates built from real function names fill the gap.
- **Preparing runs in the background** in the same process. If the app stops, the interview shows "Try again" after a restart. A job queue would be too much for one user.

## M3

- **Answers are saved first, then judged.** If the AI limit is reached, the answer waits as "pending" and can be judged later.
- **The first submitted answer counts.** Sending again returns the same result, so a double click costs nothing.
- **Only the current question is sent to the browser.** Later questions, sources and expected points cannot be read early.
- **"Clear" needs at least one expected point covered.** Otherwise plain code changes it to "Partly clear".
- **Sentences with unknown numbers are removed** from recommended answers. A number must appear in my answer, the question or the code. This does not catch invented facts without numbers.
- **The menu is hidden during an interview** to keep distractions away. "Leave and continue later" is always there.

## M4

- **Counts are saved before the AI is asked for explanations**, so a limit never hides my results.
- **Checks on the AI's text:** a quote must appear word for word in that answer, a criticism must point to an answer that was not clear, and sentences with percentages or job predictions are removed. If something fails, plain text from the verdicts takes its place.
- **"Improve first" always lists gaps before partly clear answers**, whatever order the AI used.
- **PDF comes from the browser's print dialog.** No PDF library is needed.
- **Token use is shown at the bottom of each report**, from the usage log.

## M5

- **Only the verdict "Gap" opens a gap.** "Partly clear" neither opens nor clears one.
- **A miss resets the count of clear answers.** So "fixed" means 2 clear answers with no miss in between. Missing a fixed gap opens it again.
- **"Keeps coming back"** means missed in at least 2 different interviews.
- **At most 3 gaps and 2 resume questions per interview**, so at least 2 of the 7 project questions are always new code questions.
- **A walkthrough gap is not asked twice.** That question already opens every interview, so its clear answers count towards the fix.
- **When code moves, a gap follows it** by searching for the same lines in the new commit. If the code was deleted, the gap stays open but is not asked.
- **Unsupported resume lines get no question**, because every project question must point to real code. They go straight to "Resume lines at risk". The wording is "not found in the files that were read", because the app does not read every file.
- **Question of the day:** an open gap, but never the same question two days running. Unreviewed general questions are shown with a "not reviewed yet" label so the home page works from the start; reviewed ones come first.
- **The day comes from the browser**, because the server may be in another time zone.
- **My Growth uses finished interviews only.** Gaps belong to the project, so they are the same for every role and level.
- **"Furthest behind"** sorts by the share of unclear answers in the latest interview, but only counts are shown.
- **Sample data** is made by running the real code with the fake AI, so it always matches the current screens.

## M6

- **Communication is counted from two yes/no checks per answer:** starts with the point, easy to follow. Both is Clear, one is Partly clear, none is Gap. It never changes the technical verdict or the totals.
- **Answers under 8 words are not judged for English**, because they say too little.
- **A suggested fix is shown only if it quotes words that are in the answer.** Plain code checks this.
- **For voice answers the AI is told to ignore punctuation and misheard words.** Any edit by hand still counts as a voice answer.
- **`clarity_notes` holds JSON**, because the check has several parts and is always read as a whole.
- **Voice uses only the browser's own recogniser.** The browser may send audio to its maker's service, and the screen says so. This app never receives audio.

## M7

- **Only a "Partly clear" answer gets a follow-up.** "I don't know" is already a gap, and pushing on it teaches nothing.
- **Feedback is hidden until the last follow-up is answered**, because the reason would give away what is missing. The final verdict covers everything said.
- **A follow-up is written in the same AI call as the verdict.** Each one adds one more call, so a High interview can need up to 30 judge calls out of 100 a day.
- **Follow-ups belong to their question**, so an interview always counts 10 results.
- **Docs questions leave room for at least one new code question.** With 3 gaps and 2 resume questions there is 1 docs question, not 2.
- **The model sees only the part of a docs page that shares most words with the code.** Its question must quote that part word for word, or plain code throws it away.
- **Some libraries are missing from the list** because their docs moved to another site or need scripts to show text (for example OpenAI and pandas). They are skipped, as the brief says.
- **The live page is read once, when the repo is read.** At most 1,500 characters are kept, with keys and personal data hidden. Leaving the field empty removes it.
- **Only ports 80 and 443 are allowed** for web pages.
- **The web fetcher looks up the address itself, checks it, and connects to that exact address**, while still checking the certificate for the real name. No extra dependency was needed.

## M8

- **One image serves the screens and the API**, so there is one thing to run and no cross-site setup.
- **Docker keeps its history in its own volume**, apart from the `data` folder used without Docker.
- **The token vocabulary is stored in the image**, so counting works without internet.
- **Very long answers are saved whole but shortened before they are sent:** about 5,000 characters of English fit. Without this, a long answer could never be judged and the interview would be stuck.
- **The quality script refuses fake and sample data**, and never overwrites a file that has labels.
