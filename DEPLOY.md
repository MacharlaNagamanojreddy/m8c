# Putting M8C online (free)

Frontend and API run on [Vercel](https://vercel.com) (Hobby plan), the database on
[Neon](https://neon.com) (free Postgres). Redis is not needed. Vercel allows the SMTP ports this app
uses; some other free hosts block them.

> This configuration has not been deployed yet. Expect to adjust something on the first deploy.

## 1. Database

Create a Neon project and copy its **direct** (not pooled) connection string. Then create the tables
from your machine, in the project folder:

```bash
docker compose run --rm --no-deps -e DATABASE_URL="postgresql+psycopg://USER:PASSWORD@HOST/DB?sslmode=require" backend true
```

(The container applies the migrations before it runs `true`.) Repeat this after any release that
adds a migration.

## 2. Vercel project

Import the GitHub repository in Vercel and leave the root directory as it is; `vercel.json` has the
build settings. Add these environment variables in the project settings:

| Variable | Value |
|---|---|
| `ENVIRONMENT` | `production` |
| `DATABASE_URL` | the Neon string, starting `postgresql+psycopg://` |
| `JWT_SECRET_KEY` | a new random value: `openssl rand -hex 32` |
| `APP_BASE_URL` | your site, for example `https://your-project.vercel.app` |
| `CORS_ORIGINS` | the same address |
| `EMAIL_PROVIDER`, `EMAIL_FROM`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD` | as in `backend/.env` |
| `REQUIRE_EMAIL_VERIFICATION` | `true` |
| `DISABLED_TOOLS` | `send_email` (see below) |
| `LLM_PROVIDER`, `OPENROUTER_API_KEY`, `LLM_MODEL`, `LLM_FALLBACK_MODELS` | as in `backend/.env` |
| `SEARCH_PROVIDER`, `TAVILY_API_KEY` | as in `backend/.env` |

**Keep `DISABLED_TOOLS=send_email` on a public site.** Anyone can create an account and approve their
own actions, so with it enabled a stranger could send email from your address. Password reset and
verification mail still work.

All visitors share your free model and search quotas.

## 3. After the first deploy

Register with your own email, open the verification link, then make yourself admin:

```bash
docker compose run --rm --no-deps -e DATABASE_URL="…same as above…" backend python -m app.cli set-role you@example.com admin
```

## Limits to know

- Request and login limits are counted per function instance, so they are weaker than on one server.
- A long agent run is cut off after 300 seconds.
