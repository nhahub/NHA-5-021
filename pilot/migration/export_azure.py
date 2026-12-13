"""Export an application-consistent, private NASA_DB snapshot. Read-only SQL."""
import argparse
import hashlib
import json
import os
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
import sys

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
from AI.sql_catalog import connect

# Public scientific source tables and their actual primary/foreign keys in Database/NASA.sql.
SCIENCE = {
    "Stars": ("starid", {}),
    "Planets": ("pl_name", {"hostid": "Stars"}),
    "Asteroids_NEO": ("neo_id", {}),
    "Asteroid_Approaches": ("approach_id", {"neo_id": "Asteroids_NEO"}),
    "Solar_Flares": ("flr_id", {"hostid": "Stars"}),
    "Kepler": ("kepoi_name", {"kepler_name": "Planets"}),
    "Tess": ("toi", {"hostid": "Stars"}),
    "kepler_metadata": ("kepname", {"kepname": "Kepler"}),
    "tess_metadata": ("toi", {"toi": "Tess"}),
    "Light_Curve_Signals": ("signal_id", {"kepoi_name": "Kepler", "toi": "Tess"}),
    "Light_Curve_Processing": ("signal_id", {"signal_id": "Light_Curve_Signals"}),
}
APP = {"auth.Users", "auth.UserPreferences", "research.Workspaces", "research.WorkspaceMembers",
       "research.WorkspaceOwners", "research.Messages", "research.WorkspaceInvites", "dbo.NVIPCatalogItems"}
OMIT = {"auth.PasswordCredentials", "auth.UserSessions", "dbo.sysdiagrams"}
FMT = "nvip-azure-projection-1"


def utc(column):
    # Azure uses UTC datetime2. PostgreSQL timestamps retain six fractional digits.
    return f"convert(varchar(33),convert(datetime2(6),{column}),126)+'Z'"


def per_row(table, alias, fields, order):
    # SQL Server serializes DECIMAL and BIGINT directly to JSON, without a Python float round-trip.
    return f"SELECT (SELECT {fields} FOR JSON PATH, WITHOUT_ARRAY_WRAPPER, INCLUDE_NULL_VALUES) FROM {table} {alias} ORDER BY {order}"


def queries():
    prefs = f"""(SELECT p.audio_muted,p.audio_volume,p.high_contrast,p.reduced_motion,p.color_palette,p.text_scale,
        {utc('p.updated_at')} updated_at FROM auth.UserPreferences p WHERE p.user_id=u.user_id
        FOR JSON PATH, WITHOUT_ARRAY_WRAPPER, INCLUDE_NULL_VALUES)"""
    projections = {
        "people": ("auth.Users", "u", f"""u.user_id,lower(ltrim(rtrim(u.email))) email_key,u.full_name display_name,
            u.role,u.is_active active,{utc('u.created_at')} created_at,
            {utc('u.updated_at')} legacy_updated_at,{utc('u.last_login_at')} legacy_last_login_at,
            JSON_QUERY(coalesce({prefs},'{{}}')) preferences""", "u.user_id"),
        "workspaces": ("research.Workspaces","w",f"w.workspace_id,w.title,{utc('w.created_at')} created_at","w.workspace_id"),
        "members": ("research.WorkspaceMembers","m","""m.workspace_id,m.user_id,cast(case when exists
            (select 1 from research.WorkspaceOwners o where o.workspace_id=m.workspace_id and o.user_id=m.user_id)
            then 1 else 0 end as bit) owner""","m.workspace_id,m.user_id"),
        "invites": ("research.WorkspaceInvites","v",f"""lower(v.code_hash) code_hash,v.workspace_id,
            {utc('v.expires_at')} expires_at,{utc('v.used_at')} used_at""","v.code_hash"),
        "messages": ("research.Messages","m",f"""cast(m.message_id as varchar(20)) message_id,m.workspace_id,
            m.author_id,m.client_id,m.body,{utc('m.created_at')} created_at""","m.message_id"),
        "catalog": ("dbo.NVIPCatalogItems","i","""i.release_sha,i.mission,i.candidate_id,i.priority,
            i.score,JSON_QUERY(i.payload) payload""","i.release_sha,i.mission,i.candidate_id"),
        "candidates": ("science.Candidates","c","""c.mission,c.candidate_id,c.star_id,
            JSON_QUERY((SELECT c.* FOR JSON PATH, WITHOUT_ARRAY_WRAPPER, INCLUDE_NULL_VALUES)) payload""","c.mission,c.candidate_id"),
        "signals": ("science.LightCurveSignals","s","""s.signal_id,s.mission,s.candidate_id,s.star_id,
            JSON_QUERY((SELECT s.* FOR JSON PATH, WITHOUT_ARRAY_WRAPPER, INCLUDE_NULL_VALUES)) payload""","s.signal_id"),
        "mission_summary": ("science.MissionSummary","s","s.*","s.mission"),
    }
    result = {name:[per_row(*args)] for name,args in projections.items()}
    result.update(source_records=[], source_links=[])
    for child, (key, refs) in SCIENCE.items():
        result["source_records"].append(per_row(f"dbo.[{child}]", "c",
             f"""'{child}' source_table,convert(nvarchar(400),c.[{key}]) source_id,
             JSON_QUERY((SELECT c.* FOR JSON PATH, WITHOUT_ARRAY_WRAPPER, INCLUDE_NULL_VALUES)) payload""",f"c.[{key}]"))
        for field, parent in refs.items():
            parent_key = SCIENCE[parent][0]
            result["source_links"].append(f"""SELECT (SELECT '{child}' source_table,
                convert(nvarchar(400),c.[{key}]) source_id,'{field}' source_column,'{parent}' target_table,
                convert(nvarchar(400),p.[{parent_key}]) target_id
                FOR JSON PATH, WITHOUT_ARRAY_WRAPPER, INCLUDE_NULL_VALUES)
                FROM dbo.[{child}] c LEFT JOIN dbo.[{parent}] p ON c.[{field}]=p.[{parent_key}]
                WHERE c.[{field}] IS NOT NULL ORDER BY c.[{key}]""")
    return result


def export(db, target):
    target = target.resolve()
    if target.is_relative_to(REPO):
        raise ValueError("Choose a private encrypted directory outside the project checkout.")
    target.mkdir(mode=0o700, parents=False, exist_ok=False)
    manifest = {"format": FMT, "source": "NASA_DB", "created_utc": datetime.now(timezone.utc).isoformat(), "tables": {}}
    with closing(db.cursor()) as cur:
        cur.execute("SET XACT_ABORT ON; SET TRANSACTION ISOLATION LEVEL SNAPSHOT;")
        cur.execute("SELECT DB_NAME()")
        if cur.fetchone()[0] != "NASA_DB":
            raise ValueError("Unexpected source database.")
        cur.execute("""SELECT schema_name(t.schema_id)+'.'+t.name FROM sys.tables t WHERE t.is_ms_shipped=0""")
        live = {str(row[0]).casefold() for row in cur}
        planned = {name.casefold() for name in APP | {"dbo."+name for name in SCIENCE}}
        manifest["unmapped_tables"] = sorted(live - planned - {name.casefold() for name in OMIT})
        if manifest["unmapped_tables"] or planned - live:
            raise ValueError("Database inventory changed. Review unmapped or missing tables before export: "
                             + ", ".join(sorted(set(manifest["unmapped_tables"]) | (planned-live))))
        for name, statements in queries().items():
            digest = hashlib.sha256()
            count = 0
            with (target / (name+".jsonl")).open("xb") as dest:
                for query in statements:
                    cur.execute(query)
                    for row in cur:
                        line = (row[0]+"\n").encode("utf-8")
                        dest.write(line)
                        digest.update(line)
                        count += 1
            manifest["tables"][name] = {"rows": count, "sha256": digest.hexdigest()}
        cur.execute("""SELECT (SELECT COUNT_BIG(*) FROM auth.UserPreferences),
                              (SELECT COUNT_BIG(*) FROM research.WorkspaceOwners)""")
        prefs, owners = cur.fetchone()
        manifest["user_preferences"], manifest["workspace_owners"] = int(prefs), int(owners)
        # Release the snapshot immediately. All queries above are read-only.
        db.rollback()
    (target/"manifest.json").write_text(json.dumps(manifest, indent=2)+"\n",encoding="utf-8")
    print("Private snapshot complete:", {key: value["rows"] for key,value in manifest["tables"].items()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    with closing(connect(args.server, interactive=True)) as db:
        export(db, args.output)
