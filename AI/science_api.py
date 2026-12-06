"""Read-only scientific APIs backed by the team's relational catalog."""
from contextlib import closing
from decimal import Decimal
import os
from urllib.parse import parse_qs, unquote

from AI.sql_catalog import connect


def parameters(query, allowed):
    values = parse_qs(query, keep_blank_values=True, strict_parsing=True, max_num_fields=12)
    if set(values) - set(allowed) or any(len(v) != 1 or len(v[0]) > 500 for v in values.values()):
        raise ValueError("Unexpected or repeated parameter.")
    return {key: value[0].strip() for key, value in values.items()}


def pagination(params, maximum=100):
    limit = int(params.get("limit", min(40, maximum)))
    offset = int(params.get("offset", 0))
    if not 1 <= limit <= maximum or not 0 <= offset <= 1000000:
        raise ValueError("Invalid limit or offset.")
    return limit, offset


def rows(cursor, sql, args=()):
    cursor.execute(sql, *args)
    columns = [column[0] for column in cursor.description]
    return [dict(zip(columns, (float(v) if isinstance(v, Decimal) else v for v in row))) for row in cursor]


def scientific_data(cursor, path, query):
    parts = path.removeprefix("/api/science/").split("/")
    kind = parts[0]
    if kind == "candidates" and len(parts) == 3:
        parameters(query, ())
        mission, candidate_id = (unquote(part) for part in parts[1:])
        if mission not in ("Kepler", "TESS") or not 1 <= len(candidate_id) <= 100:
            raise ValueError("Invalid candidate identity.")
        record = rows(cursor, "SELECT * FROM science.Candidates WHERE mission=? AND candidate_id=?", (mission, candidate_id))
        if not record:
            return 404, {"error": "Candidate absent from the relational catalog."}
        signals = rows(cursor, "SELECT signal_id FROM science.LightCurveSignals WHERE mission=? AND candidate_id=? ORDER BY signal_id", (mission, candidate_id))
        return 200, {"candidate": record[0], "signal_ids": [r["signal_id"] for r in signals], "source": "azure-sql"}
    if len(parts) != 1 or kind not in ("candidates", "signals", "summary"):
        return 404, {"error": "Unknown scientific resource."}
    if kind == "summary":
        params = parameters(query, {"mission"})
    else:
        fields = {"disposition"} if kind == "candidates" else {"signal_id", "candidate_id", "label", "linked"}
        params = parameters(query, fields | {"mission", "q", "star_id", "offset", "limit"})
    if "mission" in params and params["mission"] not in ("Kepler", "TESS"):
        raise ValueError("Mission must be Kepler or TESS.")
    filters, args = [], []
    for field in ("mission", "star_id", "disposition", "label", "candidate_id", "signal_id"):
        if params.get(field):
            filters.append(field + " = ?")
            args.append(params[field])
    if "linked" in params:
        if params["linked"] not in ("true", "false"):
            raise ValueError("linked must be true or false.")
        filters.append("candidate_id IS NOT NULL" if params["linked"] == "true" else "candidate_id IS NULL")
    order = "mission, candidate_id" if kind == "candidates" else "signal_id"
    if params.get("q"):
        column = "candidate_id" if kind == "candidates" else "signal_id"
        filters.append("(CHARINDEX(?, " + column + ") > 0 OR CHARINDEX(?, star_id) > 0)")
        args.extend([params["q"], params["q"]])
    where = " WHERE " + " AND ".join(filters) if filters else ""
    if kind == "summary":
        return 200, {"results": rows(cursor, "SELECT * FROM science.MissionSummary" + where + " ORDER BY mission", args), "source": "azure-sql"}
    view = "science.Candidates" if kind == "candidates" else "science.LightCurveSignals"
    limit, offset = pagination(params)
    records = rows(cursor, "SELECT * FROM " + view + where + " ORDER BY " + order +
                   " OFFSET ? ROWS FETCH NEXT ? ROWS ONLY", [*args, offset, limit + 1])
    return 200, {"results": records[:limit], "limit": limit, "offset": offset,
                 "next_offset": offset + limit if len(records) > limit else None, "source": "azure-sql"}


def serve_science(handler, url):
    try:
        import pyodbc
        server = os.environ.get("NVIP_SQL_SERVER")
        if not server:
            return handler.respond(503, {"error": "Scientific database not configured."})
        with closing(connect(server)) as db, closing(db.cursor()) as cursor:
            db.timeout = 12
            status, result = scientific_data(cursor, url.path, url.query)
    except ValueError as error:
        return handler.respond(400, {"error": str(error)[:100]})
    except ImportError:
        return handler.respond(503, {"error": "Scientific database driver unavailable."})
    except pyodbc.Error:
        return handler.respond(503, {"error": "Scientific database unavailable."})
    return handler.respond(status, result)
