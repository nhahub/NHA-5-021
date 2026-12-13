# Migrate the NVIP application database

The first rehearsal uses a private copy of NASA_DB. Azure stays the writer until the Cloudflare/Neon pilot passes the account, workspace, scientific API, model, backup and sizing checks.

## Data mapping

| Azure source | PostgreSQL target | Preservation check |
|---|---|---|
| Users and preferences | `nvip.people` | Original user IDs, names, normalized email, active flag, preferences, creation time, legacy profile/login timestamps. Explorer becomes Student. |
| Workspaces, members and owners | `nvip.workspaces`, `nvip.members` | Exact workspace IDs, member/owner pairs and private access boundaries. |
| Invitations and messages | `nvip.invites`, `nvip.messages` | Digests, expiry/use timestamps, authors, text, timestamps, retry IDs and 64-bit message IDs. A former member's historical messages do not reinstate their membership. |
| NVIP catalog and scientific candidate/signal views | `nvip.catalog`, `nvip.candidates`, `nvip.signals` | Every release and view field, both missions and original candidate/signal links. Recompute mission counts, host stars, periods and baselines. |
| Eleven base tables in `Database/NASA.sql` | `nvip_archive.source_records`, `nvip_archive.source_links` | Preserve original columns and enforce both ends of each recorded non-null foreign key, including source tables outside the web API. Only the migration operator can read this schema. |

The private source snapshot contains contact details, messages and invitation hashes. Use a new operator-only directory on encrypted storage outside Git. Raw imagery and light curves continue to use the scientific file store. The export omits password verifiers, salts and sessions. Azure timestamps are converted to UTC at PostgreSQL's microsecond precision.

## Prepare staging

1. Enable managed authentication on the staging Neon branch. Configure a trusted staging origin and the verification and recovery sender. Use controlled addresses to test delivery and identity recovery. Obtain read access to the Azure source tables, views and metadata and ensure snapshot isolation is available. Inventory drift stops export for review. [Neon authentication checklist](https://neon.com/docs/auth/production-checklist) · [Azure snapshot isolation](https://learn.microsoft.com/en-us/dotnet/framework/data/adonet/sql/snapshot-isolation-in-sql-server)
2. From the repository root install dependencies with `npm --prefix pilot ci`. Use a recent Node release with a built-in WebSocket, Python with pyodbc, Microsoft ODBC Driver 18 and PostgreSQL client tools.
3. Configure a libpq service named `nvip-staging-owner` with certificate verification. Use the staging operator to install the SQL below. Assign `nvip_web` to a separate runtime login and `nvip_harvest` to a separate harvest login. Check that both logins lack owner and other inherited privileges. The Worker and Cron job use their own secrets.
4. Provide `NVIP_MIGRATION_DATABASE_URL` through the local secret manager and independently set `NVIP_MIGRATION_EXPECTED_HOST` to the exact staging endpoint DNS name. The migration CLI checks that the encrypted URL matches that host.

```powershell
$env:PGSERVICE = 'nvip-staging-owner'
psql -X -v ON_ERROR_STOP=1 -f pilot/schema.sql -f pilot/science.sql -f pilot/paper-functions.sql -f pilot/migration/archive.sql -f pilot/auth-bridge.sql -f pilot/migration/grants.sql
```

## Rehearse and import

Set `$server` to the approved Azure SQL DNS name and `$snapshotDir` to a fresh path under a private directory. Export uses one consistent, read-only SQL transaction. A manifest written after the last file records the collection checksums and counts. Rehearsal runs PostgreSQL locally in memory. Import applies all collections in one transaction and compares each record in both directions, including nullable links and message IDs. An identical import can be repeated. A different or stale destination stops the operation.

```powershell
python -B pilot/migration/export_azure.py --server $server --output $snapshotDir
node pilot/migration/migrate.mjs rehearse $snapshotDir
node pilot/migration/migrate.mjs import $snapshotDir
```

The importer reports the number of active legacy accounts awaiting verification. The current Azure sign-in uses PBKDF2-HMAC-SHA256, 600,000 iterations and separately stored salts. Test any future credential-import mechanism against a disposable staging account before adopting it. The implemented migration uses verified recovery. Use the managed provider's administrator flow to provision the original email address, initiate verified recovery, and inspect the resulting provider identity. Store reviewed pairs in a private file such as `[{"user_id":"existing-Azure-user-ID","auth_subject":"verified-provider-ID"}]`.

```powershell
node pilot/migration/migrate.mjs link $privateIdentityMap
```

The linker checks the actual managed user's verified email, the exact managed ID and the active legacy user together. A mismatch rolls back the batch. Old workspace ownership continues to reference the original Azure application user ID.

## Cutover and rollback

1. Verify a first request after database sleep, both catalogs, candidate-to-signal links, a current and a former member, a message retry, reset-link consumption, session revocation and model responses. Measure total database bytes with indexes, new paper records and any embedding store. Run `SELECT pg_database_size(current_database())` in addition to the relation sizes in the fingerprint. Check the plan allowance.
2. Take and rehearse an Azure recovery point. Briefly pause writes for final export, import into a clean application schema on the intended target and reapply verified subject mappings for that auth tenant. Reconcile row counts, contents and private relationships. Keep the working Azure release and the previous **Neon-compatible** Worker build.
3. Once Neon accepts writes, roll back an application release by routing the previous tested Worker/static build to the **same current Neon data and auth tenant**. New accounts, preference changes and messages remain available. Switching live writes back to the earlier Azure SQL copy would require a reverse migration and verified identity recovery.
4. To exercise database recovery, pause all writers, including managed auth and paper harvesting, capture the final fingerprint and restore the latest consistent provider backup to a separate recovery branch. Point the operator to the restored branch and compare the full contents and sequence positions. A stale restore fails the comparison. A clean report plus verified sign-in, recent message, invitation status and email checks are required before traffic resumes. Record any missing write interval if a service outage prevents a final checkpoint. [Neon point-in-time restore](https://neon.com/docs/postgres/backup-restore/branch-restore)

```powershell
node pilot/migration/migrate.mjs fingerprint | Set-Content -Encoding utf8NoBOM $sourceReport
# Restore and select the separate recovery branch's verified operator connection.
node pilot/migration/migrate.mjs fingerprint | Set-Content -Encoding utf8NoBOM $restoredReport
node pilot/migration/migrate.mjs compare $sourceReport $restoredReport
```

## Reproduce the offline checks

```powershell
python -B -m unittest discover -s pilot/migration -p 'test_*.py' -v
node --test pilot/tests/migration.test.mjs
```

On 8 December 2026, three Python exporter checks passed. Node reported seven passing entries including the parent suite and six PostgreSQL scenarios. The paper route returned a correction through the public view under the web role while direct access to the notice table was denied.

The exporter tests verify all eleven scientific tables and their declared foreign keys, the read-only query plan, checksums and rejection of unknown tables. The PostgreSQL fixture covers three accounts, one workspace, a former member's historical post, an unused invite, both catalogs, linked/unlinked signals and IDs above JavaScript's safe integer range. Its restore drill writes a new message, preference and managed credential timestamp after the first checkpoint, rejects that stale state, then recovers all three changes and the updated message sequence from the later image.

Hosted identity compatibility, actual production counts and storage, email delivery, sleep latency and the provider-level restore drill remain staging checks. The fixture uses synthetic accounts locally.
