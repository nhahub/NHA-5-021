#!/usr/bin/env bash
# Run on a clean Linux runner. n8n receives no repository or cloud credentials.
set -euo pipefail
: "${RUNNER_TEMP:?missing scratch directory}"
: "${GH_TOKEN:?repository release access required}"
root="$(mktemp -d "$RUNNER_TEMP/nvip-gold.XXXXXXXX")"
tag=lightcurve-gold-batches
image=docker.n8n.io/n8nio/n8n@sha256:c2539249dee5873adad75a8e4ffb9fbe58e1de9a1ddb92991e50e7fd405c47a0
gh release view "$tag" --json assets --jq '.assets[] | [.name,.digest] | @tsv' > "$root/assets"
while read -r name digest; do
  [[ "$name" =~ ^batch-[0-9]{3}\.zip$ && "$digest" =~ ^sha256:[0-9a-f]{64}$ ]]
  gh release download "$tag" --pattern "$name" --dir "$root"
  printf '%s  %s\n' "${digest#sha256:}" "$root/$name" | sha256sum -c -
done < "$root/assets"
env -u GH_TOKEN python -u scripts/cloud_lightcurves.py "$root" &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
for _ in {1..120}; do
  if [[ -s "$root/ready" ]]; then break; fi
  if ! kill -0 "$pid" 2>/dev/null; then wait "$pid"; exit 0; fi
  sleep 1
done
number="$(cat "$root/ready")"
asset="$(printf 'batch-%03d.zip' "$number")"
docker run --rm --network host -e N8N_DIAGNOSTICS_ENABLED=false \
  -e N8N_VERSION_NOTIFICATIONS_ENABLED=false -e N8N_PERSONALIZATION_ENABLED=false \
  -v "$PWD/automation/lightcurves/workflow.json:/workflow.json:ro" \
  --entrypoint /bin/sh "$image" -ec '
    n8n import:workflow --input=/workflow.json
    n8n execute --id=050a70fd-395a-4e6f-8dd3-5913a991b482 >/tmp/execution.log 2>&1 || {
      echo "n8n failed. See the last completed Python stage above." >&2
      exit 1
    }
  '
test -s "$root/$asset"
wait "$pid"
trap - EXIT
# Append only after successful n8n completion. Never overwrite an earlier result.
gh release upload "$tag" "$root/$asset"
gh release download "$tag" --pattern "$asset" --dir "$root/verify"
cmp "$root/$asset" "$root/verify/$asset"
cat "$root/$(printf '%03d' "$number")/evaluation.json"
