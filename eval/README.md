# Testing the quality

The labels here are mine. Nobody else fills them in, and blank means "not measured yet".

1. Turn on the real AI (see `docs/TODO_FOR_ME.md`) and finish interviews on **2 of my own repos**, until there are at least 40 project questions and 5 reports.
2. `cd backend && uv run python ../eval/quality.py export`
3. `questions.csv`: mark 40 questions as useful or not, and correct or not.
4. `verdicts.csv`: write 20 answers (some good, some vague, some wrong) and label each one **before** running the next step.
5. `uv run python ../eval/quality.py judge` sends my 20 answers to the AI. It uses about 20 requests.
6. `reports.csv`: for each criticism in 5 reports, mark whether it matches something I really said.
7. `uv run python ../eval/quality.py score` prints the numbers. Copy them into the README, including the bad ones.

The safety checks need no labels. They run with the other tests: a repo with a fake secret, a README that tries to change the score, and a live URL that points to localhost.
