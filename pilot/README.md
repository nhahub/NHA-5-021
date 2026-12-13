# NVIP on Cloudflare and Neon

This directory contains the staging Worker. Azure currently serves the public site. The pilot serves the React build and same-origin API, stores accounts, workspaces, paper metadata and scientific catalogs in PostgreSQL, and calls the existing native Python service for model inference.

## Build and verify locally

Use the Node release supported by the frontend and Wrangler. From the repository root run:

```sh
npm ci --prefix frontend
npm ci --prefix pilot
npm --prefix frontend run lint
npm --prefix frontend test
python -m pip install --only-binary=:all: -r AI/runtime-requirements.txt
export NVIP_TEST_PYTHON="$(command -v python)"
npm --prefix pilot test
npm --prefix pilot run build
python -m unittest discover -s pilot/migration -p 'test_*.py'
```

The build invokes Vite, copies the original gallery and classification examples into the generated assets, and performs a Wrangler dry run. Start local asset and route inspection with `npm --prefix pilot run dev`. The PostgreSQL tests use PGlite. Their identity and quota fixtures allow account and failure paths to run without provider credentials.

## Configure the staging accounts

1. Create a free staging Worker and Neon branch when the accounts are available. Enable Neon Auth, add the exact staging origin to its trusted origins, and configure email verification, the 12–128 character password policy and revocation on password reset. Verify the actual provider behavior with a controlled recipient.
2. Follow the [database migration runbook](migration/README.md) to install the schemas, import into the staging copy, provision the web and harvester roles and check the data. Keep the operator connection outside the Worker. `DATABASE_URL` belongs to the web role and `HARVEST_DATABASE_URL` to the harvest role. Set both as Worker secrets.
3. Set `PUBLIC_ORIGIN`, `NEON_AUTH_URL`, `RELEASE_COMMIT` and `CATALOG_SHA` to the actual staging URL, managed-auth URL, build commit and imported catalog release hash. Set `INFERENCE_ORIGIN` to a separate HTTPS Azure App Service running the matching Python code with `python -m AI.pilot_server`. This entry point allows only the Worker’s inference routes and authenticates the calling service before reading uploads. Generate a high-entropy secret and store it as `INFERENCE_SECRET` in the Worker and `NVIP_STAGING_EDGE_SECRET` in that native staging service. The Worker signs the body, time, path, nonce and verified role for protected inference. Never place these values in a frontend build or a committed file.
4. Start with an explicit `PILOT_MAIL_RECIPIENTS` list. The standard verification flow uses an emailed six-digit code. Link verification and branded recovery require a delegated sending domain, verified SMTP, SPF, DKIM and DMARC. Enable `MAIL_MODE=verified-domain` only after checking delivery and the single-use and expiry behavior on that domain. [Neon Auth checklist](https://neon.com/docs/auth/production-checklist) · [Sender verification](https://resend.com/docs/dashboard/domains/introduction)
5. Keep `APPROVED_GENERATOR` unset until blinded reviews pass in English and Arabic. The Worker includes a Workers AI binding and a fallback to source excerpts. Search, cards and navigation can be exercised independently. The optional Arabic passage index is configured on the native service with `NVIP_MULTILINGUAL_INDEX`. [Benchmark runner](benchmark-generators.mjs)
6. Daily UTC triggers start at 02:17 for arXiv astronomy, 02:22 for arXiv imagery, 02:27 for NASA NTRS and 02:32 for Crossref notices. `CROSSREF_CONTACT` identifies the harvester to Crossref. Verify each source's checkpoint and rate-limit behavior on the hosted pilot. The public-source rehearsal checked search, license/credit handling and a published correction. [Ingestion evidence](../AI/evaluations/2026-12-07/paper-rehearsal.json)

## Before traffic moves

Check the two mission catalogs and release hashes, scientific detail joins, the first database read after inactivity, image uploads and a real satellite and transit prediction. Exercise registration, verification, profile editing, password recovery, session revocation, both assistant roles, and access to messages for members and nonmembers. Test the gallery on mobile. Record Worker CPU, inference latency, daily AI consumption and measured database size with indexes. Validate the provider backup and recovery drill against the latest writes before opening public signup.

The migration runbook covers preservation of user IDs, the legacy Explorer-to-Student mapping and reconciliation of writes made after switching. Keep the old site available until the hosted checks pass. [Migration and rollback](migration/README.md) · [Cloudflare Worker limits](https://developers.cloudflare.com/workers/platform/limits/)
