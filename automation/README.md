# NVIP private research feed

The separate [Kepler and TESS Gold workflow](lightcurves/README.md) runs independently of this paper service.

This local Compose stack runs independently of Azure SQL. The public backend keeps its local research collection until a private index is configured. Do not enable both this scheduler and the pilot Worker cron for the same data.

For an always-on machine without Docker, use the [private Linux deployment](native/README.md). Choose one active scheduler.

## Local installation

Run the commands below in the automation directory. Generate independent random values of at least 32 bytes for PAPER_DB_PASSWORD, FEED_DB_PASSWORD and NVIP_PAPER_TOKEN in the ignored .env file. Never reuse production credentials. Optionally set CROSSREF_CONTACT to the project's contact address. Pin N8N_TAG to the tested deployment image before transferring to an always-on host.

~~~sh
docker compose config -q
docker compose up -d --build
docker compose ps
docker compose exec -T n8n n8n import:workflow --separate --input=/workflows/
~~~

Initialize the local owner at http://localhost:5689 before importing. Set NVIP_N8N_PORT in .env to select a different loopback port if needed. Publish the six imported workflows from the n8n editor after checking their Cairo schedules. A local machine must be running for schedules to fire. Collection starts with yesterday UTC. The resume workflow catches up from the last committed source page. A job lock prevents overlapping writes. A deferred source keeps its cursor and respects the provider cooldown. The indexer runs at the end of each harvest or reconciliation.

## Operations and recovery

The six workflows accept both a schedule and a manual start from the editor. All times use Africa/Cairo. Collection is daily at 02:00, notices at 04:00 and catch-up at 06:30, 12:30 and 18:30. Evaluation and reporting run on Fridays at 05:00 and 05:30. Training runs on the first day of the month at 01:00, conditional on the review threshold.

Use the following from PowerShell to check progress. Replace the model argument when an approved encoder changes.

~~~powershell
docker compose exec -T n8n n8n list:workflow --active=true
Get-Content -Raw verify.sql | docker compose exec -T database psql -U nvip_feed -d papers -v model=e5-614241f6
~~~

Check each source independently. A completed workflow can report deferred if an upstream provider sets a cooldown. Catch-up retains its page cursor and respects retry_after. A database lock rejects concurrent jobs. Let the running job finish before trying again. A healthy scheduler alone cannot establish that the search index is current.

For a manual dry configuration check, use the report job. The collection job performs real network reads and persists public metadata.

~~~sh
docker compose exec -T feed node -e "fetch('http://feed:8792/jobs/report',{method:'POST'}).then(r=>r.json()).then(console.log)"
docker compose exec -T feed node -e "fetch('http://feed:8792/jobs/collect',{method:'POST'}).then(r=>r.json()).then(console.log)"
~~~

Set NVIP_PAPER_URL to http://127.0.0.1:8791 and supply the same NVIP_PAPER_TOKEN to the local Python backend through the process environment. Remote use requires HTTPS. Never route Azure to a developer laptop. The scheduler and job endpoints must stay private. Database initialization SQL runs only on an empty volume. Use a backup and reviewed migrations for an existing database.

## Publish to the existing Azure app

The optional snapshot connection sends paper metadata and eligible arXiv excerpts from the existing local scheduler to the website over HTTPS. Set a dedicated random `NVIP_PAPER_PUSH_TOKEN` in the feed's ignored environment file and as a private app setting on Azure. Set Azure's `NVIP_PAPER_SNAPSHOT_PATH` to `/home/data/nvip/papers.json`. Keep the editor and job ports private. Rebuild and recreate only the feed service. The active collect, resume and notices workflows publish automatically after indexing. Running `POST /jobs/index` from inside the feed container publishes immediately without harvesting new sources.

Azure searches the most recent 400 works and up to 1,600 eligible excerpts with keyword retrieval. Invalid or older snapshots are rejected and the previous copy remains available. After 48 hours without a fresh export, Azure stops citing snapshot excerpts and uses the original research sources. The local scheduler needs a running PC for new updates. To restore the separate hosted feed mode, configure the existing HTTPS reader URL and token.

## Collect when the PC is off

The [GitHub workflow](../.github/workflows/cloud-papers.yml) runs the existing n8n Resume workflow on an ephemeral Linux runner. It triggers collection and corrections at 02:27 and 14:27 Cairo time, then indexes and sends a licensed snapshot to Azure. It restores and saves a paper-only PostgreSQL checkpoint in Azure App Service storage. No account records, credentials or collection state go into a Git branch, cache or artifact.

Each run reads its own completed Resume record from PostgreSQL. The publisher retries transient network and service failures up to twice with the same snapshot bytes. Azure can acknowledge a repeated upload as unchanged. Authentication, validation and revision conflicts stop the upload. The runner checks the live capture timestamp and both counts against the receipt before saving the next checkpoint. A source deferral identifies the affected collection in the job warning even if the upload succeeds. Both arXiv sets share a cooldown across runs. A rate limit preserves the page cursor and leaves NASA and Crossref processing available. The collector waits four seconds between consecutive arXiv requests in line with the [archive policy](https://info.arxiv.org/help/api/tou.html).

On failure, check the reported stage and HTTP status in Actions. Leave the previous checkpoint intact and use **Run workflow** on main to resume after resolving the failure. Confirm the live timestamp and counts in [public health](https://ai-in-space.azurewebsites.net/api/health) and check individual source freshness in the signed-in researcher view. Weekly reporting and monthly training are separate from the cloud collection schedule.

Cloud scheduling requires the repository variable `NVIP_CLOUD_PAPERS=true`, the Actions secret `NVIP_PAPER_PUSH_TOKEN`, and the existing Azure deployment identity. The checkpoint is stored separately from the website's published index at `/home/data/nvip/papers.checkpoint`. Use a fresh local checkpoint for the initial cutover and keep one scheduler writing to the live feed. An Actions quota exhaustion pauses collection because the account has a $0 spending cap. The last available snapshot is valid for 48 hours. The local editor is still useful for reviewing the workflows. Monthly training remains a separate reviewed task.

To check a run, open **Cloud n8n paper collection** under repository Actions. A successful run reports the number of papers and passages published, then confirms the collection checkpoint was saved. Compare the published time in the website's health endpoint with the run. A Researcher can also check the Paper feed updates on the literature page.

## Evidence and evaluation

Bronze stores the permitted normalized source payload for each version in paper_history. Silver groups aliases, DOI relationships and notices in paper_search. Gold indexes currently eligible arXiv abstracts with attribution, CC BY 4.0 or CC0 rights and no known correction or withdrawal. NTRS and Crossref are metadata sources. This implementation does not collect full papers. Updating or withdrawing a record removes stale excerpts from retrieval even if their vectors still exist.

The feed combines multilingual E5-small with PostgreSQL lexical search via reciprocal rank fusion. English answers rerank current excerpts with local evidence and require exact quote support. Arabic responses surface source passages. The lexical rank function is PostgreSQL ts_rank_cd. A separate BM25, BGE and generator bake-off remains outstanding.

Place independent reviewer-approved JSON lines in review/questions.jsonl. Each line requires work, passage_id, reviewer, approved (true), question, language (en or ar) and split (train, validation or test). Source texts and publication dates come from the active database. Train families must predate validation, which must predate test. Keep held-out families separate. Never copy private chat logs into the review panel.

The monthly training job requires 100 new unique approved training pairs and multiple publication families. It uses in-batch negatives, seed 41 and a separate candidate directory. Validation is scored by language. It never deploys a candidate. Leave NVIP_FEED_ENCODER unchanged until the independent evidence, citation and abstention gates pass. For approved promotion, set the encoder to the selected candidate name and recreate the feed service. Restore the former name and recreate the service for rollback. Recheck notices after restoration.

Run npm ci --ignore-scripts in pilot and automation, then npm test in both directories and python -m unittest test_encoder in automation. Check source freshness via the signed-in researcher paper-sync endpoint. Availability requires a successful sync, not merely configuration. Keep scheduler, model and PostgreSQL volume backups together.
