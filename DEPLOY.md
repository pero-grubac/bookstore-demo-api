# Deploying the live demo

## Demo data and reset

The live demo's data is replaced with the demo data every 6 hours, so whatever visitors change disappears and every demo cap starts again.

### What the demo data is

`python -m app.seed` builds it (the data is in [`app/seed/data.py`](app/seed/data.py)):

- **Catalog:** 37 public-domain books by 14 authors, world and Serbian classics, in 10 categories. The descriptions and bios were written for this project. The ISBNs are made up (valid check digits).
- **Accounts:**
  - `demo.customer1@example.com` … `demo.customer5@example.com` (ids 1–5) and `demo.admin@example.com` (id 6). They are demo accounts, all with the public password `bookstore-demo`.
  - With `OWNER_EMAIL` and `OWNER_PASSWORD` set, also the owner's admin account (id 7), which is not a demo account.
- **Orders:** 12 orders, dated over the last four weeks, in every status. Each has the confirmation e-mail the worker would have recorded. Stock is about 300 per book, less what the orders took.

### Commands

```bash
python -m app.seed                                  # seed an empty database; otherwise change nothing
python -m app.seed reset --yes                      # delete ALL data, seed again
python -m app.seed reset --yes --require-owner      # ...and fail unless OWNER_EMAIL/OWNER_PASSWORD are set
python -m app.seed check                            # Alembic revision and row counts match a fresh seed
```

A reset:

1. Refuses to run unless `DEMO_MODE=true` or `ENVIRONMENT=development`.
2. Refuses a database whose Alembic revision isn't the code's head.
3. In one transaction:
   - empties every table except `alembic_version` (PostgreSQL: `TRUNCATE … RESTART IDENTITY CASCADE`, waiting at most 15 s for locks);
   - seeds again;
   - commits.

   If anything fails, nothing changes.
4. Clears the cached books (`books:*`) if Redis is configured and reachable. Otherwise it only says so; cached entries expire within `CACHE_TTL_SECONDS` (60 s).

Because the ids restart, a visitor who is signed in stays signed in to the same demo account. Only their changes are gone.

### The scheduled workflow

[`reset-demo.yml`](.github/workflows/reset-demo.yml) runs at minute 17 of every sixth hour (UTC), and by hand from the Actions tab.

- It runs `reset --yes --require-owner`, then `check`.
- It uses the `live-demo-database` concurrency group, so it never runs during a migration ([`migrate.yml`](.github/workflows/migrate.yml)).
- It talks only to the database. It doesn't call Render or wake the API.
- It can't reach Render Key Value (internal only), so it skips the cache.

One-time setup on GitHub, under **Settings → Environments → New environment** `live-demo-reset`:

- **Deployment branches:** selected branches, only `master`.
- **No required reviewers:** the scheduled run must start unattended.
- **Environment secrets:**

| Secret | Value |
|--------|-------|
| `DATABASE_URL` | The Neon **direct** connection string (host without `-pooler`), the same one the migrations use |
| `OWNER_EMAIL` | Your own admin account's e-mail |
| `OWNER_PASSWORD` | Its password |

Order matters on the first deploy and after every new migration:

1. Run **Migrate live demo database**.
2. Then run **Reset live demo data** by hand once.

Until the migration has run, the reset fails and changes nothing (the revision check). This is also how the empty production database gets its first data.

### Things to know

- **GitHub turns schedules off.** In a public repository, scheduled workflows are disabled after 60 days without repository activity. GitHub doesn't define the activity exactly; assume the scheduled runs themselves don't count.
  - If the resets stop, open **Actions → Reset live demo data** and click **Enable workflow**.
  - Scheduled runs always use the latest commit on `master`, and they can start late when GitHub is busy.
- **Neon.**
  - The Free plan's compute suspends after 5 minutes without queries. Each reset wakes it for a few seconds, plus those 5 idle minutes: four times a day at 0.25 CU, roughly 3 CU-hours a month. Compare that with the plan's current monthly allowance on Neon's pricing page.
  - At the time of writing, Neon documents no deletion of inactive Free projects.
- **Render Key Value** is not touched by the reset. It holds only the book cache, which expires within 60 s, and the queued e-mail tasks.
- **A failed run** shows in the Actions tab (GitHub notifies the user who last changed the workflow's `cron` line, depending on their notification settings). The demo keeps running with the old data until the next successful reset.
