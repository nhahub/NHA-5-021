#!/usr/bin/env bash
# Initial installation on a dedicated Debian host, from a clean reviewed checkout.
set -euo pipefail
umask 027
cd "$(dirname "$0")/../.."
[[ $EUID == 0 && -d /run/systemd/system ]] || { echo "Use root on a systemd Linux host"; exit 1; }
for tool in node npm python3.11 openssl runuser psql systemctl curl; do command -v "$tool" >/dev/null; done
[[ $(node -p 'process.versions.node.split(".")[0]') == 24 && -x /usr/bin/node ]] || { echo "Install Node 24 in /usr/bin"; exit 1; }
base=/opt/nvip-research
[[ ! -e "$base" && ! -e /etc/nvip-feed.env && ! -e /etc/nvip-n8n.env ]] || { echo "Existing installation, stopping"; exit 1; }
for unit in nvip-encoder nvip-feed nvip-n8n; do
  if id "$unit" >/dev/null 2>&1 || [[ -e /etc/systemd/system/$unit.service ]]; then echo "Existing account or unit $unit"; exit 1; fi
done
admin() { runuser -u postgres -- psql -XAt -v ON_ERROR_STOP=1 "$@"; }
[[ $(admin -c "SELECT current_setting('server_version_num')::int/10000") == 17 ]]
[[ $(admin -c "SELECT count(*) FROM pg_available_extensions WHERE name='vector'") == 1 ]]
[[ $(admin -c "SELECT count(*) FROM pg_database WHERE datname='papers'") == 0 ]]
[[ $(admin -c "SELECT count(*) FROM pg_roles WHERE rolname='nvip_feed'") == 0 ]]
install -d -m 755 "$base" "$base/automation" "$base/pilot/src"
for unit in nvip-encoder nvip-feed nvip-n8n; do
  useradd --system --home-dir "/var/lib/$unit" --create-home --user-group --shell /usr/sbin/nologin "$unit"
  chmod 700 "/var/lib/$unit"
done
install -d -m 700 -o nvip-feed -g nvip-feed /var/lib/nvip-feed/review
install -m 644 automation/{feed.mjs,indexer.mjs,snapshot.mjs,encoder.py,package*.json} "$base/automation/"
install -m 644 pilot/package*.json "$base/pilot/"
install -m 644 pilot/src/{papers,http}.mjs "$base/pilot/src/"
python3.11 automation/native/render.py "$base/imports"
chmod 755 "$base/imports"
chmod 644 "$base"/imports/*.json
# Install dependencies without granting the daemon accounts write access to code.
(
  umask 022
  npm ci --prefix "$base/pilot" --omit=dev --ignore-scripts
  npm ci --prefix "$base/automation" --omit=dev --ignore-scripts
  install -d -m 755 -o nvip-n8n -g nvip-n8n "$base/scheduler"
  (cd "$base/scheduler" && runuser -u nvip-n8n -- npm install --prefix "$base/scheduler" --omit=dev --save-exact n8n@2.50.12)
  chown -R root:root "$base/scheduler"
  python3.11 -m venv "$base/env"
  "$base/env/bin/pip" install --index-url https://download.pytorch.org/whl/cpu torch==2.7.1
  "$base/env/bin/pip" install sentence-transformers==5.1.2 transformers==4.57.3
)
umask 077
FEED_DB_PASSWORD=$(openssl rand -hex 32)
printf 'PGPASSWORD=%s\nNVIP_PAPER_TOKEN=%s\n' "$FEED_DB_PASSWORD" "$(openssl rand -hex 32)" > /etc/nvip-feed.env
printf 'N8N_ENCRYPTION_KEY=%s\n' "$(openssl rand -hex 32)" > /etc/nvip-n8n.env
admin -c 'CREATE DATABASE papers'
for script in pilot/schema.sql pilot/paper-functions.sql automation/index.sql; do admin -d papers < "$script"; done
export FEED_DB_PASSWORD
runuser -u postgres --whitelist-environment=FEED_DB_PASSWORD -- psql -X -v ON_ERROR_STOP=1 -d papers < automation/role.sql
unset FEED_DB_PASSWORD
for unit in nvip-encoder nvip-feed nvip-n8n; do
  install -m 644 "automation/native/$unit.service" "/etc/systemd/system/$unit.service"
done
systemctl daemon-reload
systemctl enable --now nvip-encoder nvip-feed nvip-n8n
echo "Services installed. Complete owner setup, data transfer and checks before activating the schedules."
