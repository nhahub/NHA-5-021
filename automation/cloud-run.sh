#!/usr/bin/env bash
set -euo pipefail
: "${NVIP_CHECKPOINT_TOKEN:?Azure App Service access token required}"
: "${NVIP_PAPER_PUSH_TOKEN:?Paper publishing token required}"
: "${RUNNER_TEMP:?Runner temporary directory required}"

cd "$(dirname "$0")"
work="$(mktemp -d "$RUNNER_TEMP/nvip-papers.XXXXXXXX")"
umask 077
auth="$work/azure-header"
printf 'Authorization: Bearer %s\n' "$NVIP_CHECKPOINT_TOKEN" > "$auth"
checkpoint=https://ai-in-space.scm.azurewebsites.net/api/vfs/data/nvip/papers.checkpoint
dump="$work/papers.dump"
export PAPER_DB_PASSWORD FEED_DB_PASSWORD NVIP_PAPER_TOKEN
PAPER_DB_PASSWORD="$(openssl rand -hex 32)"
FEED_DB_PASSWORD="$(openssl rand -hex 32)"
NVIP_PAPER_TOKEN="$(openssl rand -hex 32)"
compose=(docker compose --project-name nvip-cloud -f compose.yaml -f compose.cloud.yaml)
db() { "${compose[@]}" exec -T database "$@"; }
finish() {
  "${compose[@]}" down --volumes --timeout 3 >/dev/null 2>&1 || :
  rm -f -- "$auth" "$dump" "$work/headers" "$work/receipt" "$work/health"
}
trap finish EXIT

curl --fail --silent --show-error --max-time 45 --retry 2 \
  --header "@$auth" --dump-header "$work/headers" --output "$dump" "$checkpoint"
test "$(stat -c %s "$dump")" -le 12582912
etag="$(awk 'tolower($1)=="etag:" {sub(/\r$/,"",$2); value=$2} END{print value}' "$work/headers")"
test -n "$etag"
"${compose[@]}" up -d --build --wait --wait-timeout 120 database encoder feed
db pg_restore --single-transaction --exit-on-error --no-owner --no-privileges --dbname=papers --username=postgres < "$dump"
echo "Restored private collection checkpoint."

# Run the same imported n8n workflow and its existing catch-up job. Credentials stay in the feed process.
"${compose[@]}" run --rm --no-deps n8n import:workflow --input=/workflows/resume.json
# Read only this execution's committed receipt, never console text or a restored job.
psql_feed() { db psql -X -qAt -v ON_ERROR_STOP=1 -U postgres -d papers "$@"; }
started="$(psql_feed -c 'SELECT clock_timestamp()')"
test -n "$started"
cli_status=0
"${compose[@]}" run --rm --no-deps n8n execute --id=ab20e6fd-0052-5df1-ba3a-9b1d66ad0382 --rawOutput \
  >/dev/null || cli_status=$?
psql_feed -v since="$started" > "$work/receipt" <<'SQL'
SELECT jsonb_build_object(
  'state', result->>'status', 'stage', result->>'stage', 'http', result->'httpStatus',
  'snapshot', result->'snapshot',
  'deferred', (SELECT jsonb_agg(source ORDER BY source) FROM nvip.harvest WHERE last_error IS NOT NULL)
)
FROM nvip.feed_jobs
WHERE job='resume' AND started >= :'since'::timestamptz AND finished IS NOT NULL;
SQL
if ! python3 verify_receipt.py "$work/receipt"; then
  echo "No verified publication. n8n exit status $cli_status. Previous checkpoint retained." >&2
  exit 1
fi
if (( cli_status != 0 )); then
  echo "::warning::n8n exited with status $cli_status after recording a receipt. Confirming delivery directly."
fi

# A current but older snapshot is not proof that this run reached the site.
verified=0
for delay in 0 3 8; do
  sleep "$delay"
  if curl --fail --silent --show-error --max-time 20 https://ai-in-space.azurewebsites.net/api/health \
      --output "$work/health" && python3 verify_receipt.py "$work/receipt" "$work/health"; then
    verified=1
    break
  fi
done
if (( !verified )); then
  echo "Live snapshot does not match this run. Previous checkpoint retained." >&2
  exit 1
fi

db pg_dump -Fc --data-only --no-owner --no-privileges --dbname=papers --username=postgres \
  -t nvip.papers -t nvip.paper_history -t nvip.harvest -t nvip.retracted \
  -t nvip.paper_notices -t nvip.feed_jobs -t nvip.feed_vectors > "$dump"
test "$(stat -c %s "$dump")" -le 12582912
curl --fail --silent --show-error --max-time 60 --retry 2 -X PUT --header "@$auth" \
  --header "If-Match: $etag" --upload-file "$dump" "$checkpoint" > /dev/null
echo "Saved the updated collection checkpoint in Azure."
