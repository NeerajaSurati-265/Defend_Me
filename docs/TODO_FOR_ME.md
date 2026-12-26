# To do: only I can do these

- [ ] **Do not put this online until access codes are added.** Until then every visitor would share my history and my Groq quota.
- [ ] Answer the questions in `docs/DEFENSE.md`.

## Turn on the real AI (about 5 minutes, free)

- [ ] Go to https://console.groq.com and sign up. No card is needed for the free plan.
- [ ] Open https://console.groq.com/keys, choose **Create API Key**, name it `defend-it`, and copy the key. It is shown once.
- [ ] In the project folder, run `cp .env.example .env`.
- [ ] In `.env`, set `LLM_PROVIDER=openai_compatible` and paste the key after `LLM_API_KEY=`. Leave the other lines.
- [ ] Open https://console.groq.com/settings/limits and compare with the four `LLM_..._PER_...` lines in `.env`. Change them if yours differ.
- [ ] Restart the app. The "Fake AI mode" banner disappears. Real history starts empty, in its own database.
- [ ] Never paste the key into code, a commit or a screenshot. If it leaks, delete it on the same page and make a new one.

## Review the 60 general questions

- [ ] Open `backend/app/data/general_questions.json`. The questions are drafts written by an AI.
- [ ] For each one, check that the question is useful and the explanation is right. Edit or replace weak ones, and keep the `id`.
- [ ] Change `"reviewed": false` to `"reviewed": true` only for questions you have checked yourself.

## Move my key out of `.env.example` (do this first)

- [ ] A key was pasted into `.env.example`. Git tracks that file, so the next `git add .` or `git commit -a` would publish it. It is **not** in any commit so far.
- [ ] Run `cp .env.example .env`, then `git checkout .env.example`. The key is now only in `.env`, which git ignores.
- [ ] In `.env`, set `LLM_PROVIDER=openai_compatible` to turn on the real AI.

## Use it and measure it

- [ ] Finish interviews on 2 of my own repos with the real AI.
- [ ] Follow `eval/README.md`: mark 40 questions, write and label 20 answers, check 5 reports.
- [ ] Copy the real numbers into the README, including where it fails.
- [ ] Try voice answers with a real microphone. Only a simulated one was tested.
- [ ] Compare the tokens shown at the end of a report with the free daily limit, to see how many interviews fit in a day.

## Launch

- [ ] Push the commits to GitHub. Nothing was pushed.
- [ ] Record the demo with `docs/DEMO.md`.
- [ ] Ask 5 classmates to finish an interview on my computer and read their report.
- [ ] Ask for the next step: access codes, Render and Turso. Only then put it online.
