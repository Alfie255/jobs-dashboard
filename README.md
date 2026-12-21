# Jobs Dashboard

A Mistral Studio app for discovering remote technology jobs and preparing resume-grounded application drafts.

## Features

- Profile and resume management, including PDF reading through Mistral OCR.
- Manual searches across LinkedIn, Indeed, and Fursa with source-specific errors.
- Postgres-backed job deduplication, ranking, and application drafts.
- Direct links to the original job pages. The app never submits applications.

## Run locally

1. Run `bun run install-all`.
2. Set `MISTRAL_API_KEY` in the gitignored `.env` file.
3. Start Docker for the local Postgres database, or set `DATABASE_URL` to your own Postgres.
4. Run `mistral dev` and open the local app URL.

## Checks

- `bun run check`
- `bunx nx run web:test`
- `bash tools/uv.sh run --all-packages pytest apps/api/tests`
- `bunx nx run worker:test`
- `bunx nx run worker:semgrep`

## Deploy

Commit and push the app, install the Mistral GitHub App on the repository, then run `mistral deploy` from an authenticated CLI session. The workspace plan must support managed apps.
