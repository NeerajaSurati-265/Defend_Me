# Deploy

## Now: on my own computer

```sh
docker compose up --build -d     # start, or update after a change
docker compose logs -f           # watch the logs
docker compose down              # stop; the history stays
```

- Open http://127.0.0.1:8002. The port is open to this computer only.
- Settings come from `.env`, which is never copied into the image.
- The history is in the Docker volume `history`. `docker compose down -v` deletes it for good.

Back up the history:

```sh
docker compose cp app:/data ./data-backup
```

## Later: online

**Do not put it online until access codes are added.** That is the next step after M8: private access codes, Render's free plan and a hosted Turso database. None of it is built yet.

What is already prepared:

- Every project has an owner, and every query filters by it. `backend/app/api/owner.py` is the one place that decides who the owner is.
- `backend/app/db.py` is the only file that knows the database.
- `HOST` and `PORT` come from the environment.
- One Docker image holds the screens and the API.

Before it goes online:

- [ ] Access codes work, and a request without one is refused.
- [ ] Two codes can't see each other's projects, answers, gaps or reports.
- [ ] Each code has its own limit on AI use, so one person can't use up the day.
- [ ] The key is set in the host's settings, not in a file or the image.
- [ ] The history survives a restart of the server.
