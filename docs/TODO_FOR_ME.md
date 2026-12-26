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
