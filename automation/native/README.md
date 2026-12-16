# NVIP research on one always-on Linux machine

Use this installation when the developer PC can be off. It requires a dedicated Linux host with persistent storage and no Docker daemon. There is no automatic provisioning, DNS change or purchase. Check the host's free limits first. A suspended host cannot run the Cairo schedules.

## Before using the host

- Target a clean Debian 12 x86-64 system with systemd, Python 3.11 and venv, Node 24 in /usr/bin and npm, PostgreSQL 17 with pgvector installed, curl and OpenSSL. Keep PostgreSQL local with password authentication on localhost. Use a dedicated account for administration. Do not share the host with untrusted users.
- Budget at least 4 GiB RAM and 15 GiB free disk as a starting estimate. Allow more for monthly training. Monitor disk and memory before enabling that job. The measured local services used around 1.2 GiB combined at one idle snapshot. No Linux capacity test has run.
- The package uses n8n Community Edition via npm. The selected npm distribution is 2.50.12. Recheck package security, compatibility and support at install time. The local container reported a different release. Import the six workflow definitions only. Never copy the local n8n SQLite store into a different release.
- Use SSH keys. Permit inbound SSH from administrators only. Keep 5432, 5678 and 8791–8793 private. Only the optional read proxy needs HTTPS. The feed job port and encoder trust other local services. Use this setup only on a single-tenant host.

## Install and verify

From the reviewed repository root on the empty host, run the following once. The installer stops if the database, service users or deployment directory exist. It generates separate local secrets and starts services without publishing any schedules. Review any partial setup before retrying.

~~~sh
sudo bash automation/native/install.sh
sudo systemctl status nvip-encoder nvip-feed nvip-n8n --no-pager
sudo ss -lnt
curl -fsS http://127.0.0.1:5678/healthz
curl -fsS -X POST http://127.0.0.1:8792/jobs/report
~~~

Use `ssh -L 5678:127.0.0.1:5678 USER@HOST` from the administrator computer, then open http://localhost:5678 and create the owner account. Import the files in /opt/nvip-research/imports through the editor after copying them to the administrator machine. They point to loopback, contain no credentials and start inactive. Check the time zone and each destination. If outbound request controls block the job, allow only the local feed for this private scheduler. Never publish the job API to the internet.

## Transfer and cutover

1. Keep the new schedules inactive. Pause the old NVIP schedules only for the final copy. Verify no harvest is running. Keep a current backup, its SHA-256 and the last known good installation. The local rehearsal on 15 December restored all seven tables and verified 23 source rows, 21 searchable works, four source cursors and 26 live vectors. Recheck current counts at cutover.
2. Export via the source PostgreSQL host. The following uses a POSIX shell and writes outside the repository. Transfer the files over SSH. Do not include account data or n8n credentials.

~~~sh
umask 077
pg_dump -U postgres -d papers -Fc --data-only --no-owner --no-acl \
  -t nvip.papers -t nvip.paper_history -t nvip.harvest -t nvip.retracted \
  -t nvip.paper_notices -t nvip.feed_jobs -t nvip.feed_vectors > papers.dump
sha256sum papers.dump > papers.sha256
~~~

3. In the backup directory check the hash, then restore a trusted export to the empty tables using the local database administrator. Adjust the filenames to match the backup. Keep the service secrets in /etc and out of logs.

~~~sh
sha256sum -c papers.sha256
sudo -u postgres pg_restore --single-transaction --no-owner --no-acl -d papers < papers.dump
~~~

4. From the checkout compare both hosts using the same verification query. Run the report and catch-up jobs, check the timestamps again and confirm there are no duplicate citations. Verify search and generation with permitted sources. The first embedding request downloads the pinned encoder into /var/lib/nvip-encoder/cache. Reviewed training examples belong in /var/lib/nvip-feed/review/questions.jsonl with read access for nvip-feed only.

~~~sh
sudo -u postgres psql -X -d papers -v model=e5-614241f6 < automation/verify.sql
curl -fsS -X POST http://127.0.0.1:8792/jobs/resume
sudo -u postgres psql -X -d papers -v model=e5-614241f6 < automation/verify.sql
~~~

5. Publish the six workflows in n8n only after checking the old scheduler is paused. Confirm completion of the next scheduled collection and replay after restart. The monthly job still requires 100 new reviewed positives. It never automatically replaces a model.
6. For Azure integration, point a controlled DNS name at the host. Use the [Caddy configuration](Caddyfile) with NVIP_PAPER_HOST set to that hostname. Confirm unauthenticated reads return 401 and /jobs/report returns 404. Configure the Azure app's NVIP_PAPER_URL as the HTTPS origin and transfer only NVIP_PAPER_TOKEN from /etc/nvip-feed.env through protected app settings. Test researcher paper-sync and search, anonymous denial and the normal catalog. Never send the database password to Azure.
7. Back up PostgreSQL, /var/lib/nvip-n8n, reviewed examples, model lineage and the two /etc/nvip-*.env files separately with encryption. To roll back, disable the new scheduler first, remove the optional feed settings on Azure, preserve any newer rows and cursors, and resume one scheduler only.
