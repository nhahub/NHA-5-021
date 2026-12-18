"""Serve the versioned project catalog from Azure SQL using the app's managed identity."""
import json
import re
import time
from contextlib import closing

from AI.site_mode import database_name, quota_pause


def connect(server, *, interactive=False, timeout=8):
    if quota_pause():
        raise ConnectionError("Database monthly allowance exhausted")
    import pyodbc

    if not re.fullmatch(r"[a-z0-9-]+\.database\.windows\.net", server):
        raise ValueError("Expected the Azure SQL logical server's full DNS name")
    authentication = "ActiveDirectoryInteractive" if interactive else "ActiveDirectoryMsi"
    return pyodbc.connect(
        "Driver={ODBC Driver 18 for SQL Server};"
        f"Server=tcp:{server},1433;Database={database_name()};Authentication={authentication};"
        "Encrypt=yes;TrustServerCertificate=no;LongAsMax=yes;",
        timeout=timeout,
    )


class CatalogUnavailable(Exception):
    pass


def sql_state(error):
    state = error.args[0] if error.args else None
    return state if isinstance(state, str) and re.fullmatch(r"[A-Z0-9]{5}", state) else "unknown"


def is_transient_connection_error(error):
    return (
        sql_state(error) in {"08001", "08003", "08006", "08S01", "HYT00", "HYT01"}
        or any(re.search(r"\((?:40197|40501|40613|10928|10929|49918|49919|49920)\)", str(detail))
               for detail in error.args[1:])
    )


def catalog_connection(server, driver, *, verify=False):
    # Retry only connection establishment. A resuming serverless database may
    # initially refuse a login. Permanent authentication failures surface immediately.
    # The browser separately bounds readiness checks. Bound this individual
    # pre-verification connection phase, including the stale-pool probe.
    deadline = time.monotonic() + 10
    for attempt in range(3):
        try:
            db = (connect(server, timeout=max(1, min(5, int(deadline - time.monotonic()))))
                  if verify else connect(server))
            if verify:
                try:
                    db.timeout = max(1, min(3, int(deadline - time.monotonic())))
                    with closing(db.cursor()) as cursor:
                        cursor.execute("SELECT 1").fetchone()
                except Exception:
                    db.close()
                    raise
            return db
        except driver.Error as error:
            if not is_transient_connection_error(error) or attempt == 2:
                raise
            wait = (0.3, 0.8)[attempt] if verify else 1 + attempt
            if verify and time.monotonic() + wait + 1 >= deadline:
                raise
            time.sleep(wait)


def search_sql_catalog(server, release, search, mission, priority, *, limit=40, offset=0):
    """Query the same catalog release and return the same records as the file backend."""
    try:
        import pyodbc
    except ImportError as error:
        raise CatalogUnavailable("SQL driver unavailable") from error
    try:
        with closing(catalog_connection(server, pyodbc)) as connection:
            connection.timeout = 10
            with closing(connection.cursor()) as cursor:
                cursor.execute(
                    "SELECT TOP (1) 1 FROM dbo.NVIPCatalogItems WHERE release_sha = ?", release
                )
                if cursor.fetchone() is None:
                    raise CatalogUnavailable("Catalog release missing")
                cursor.execute(
                    """
                    SELECT payload FROM dbo.NVIPCatalogItems
                    WHERE release_sha = ?
                      AND (? = '' OR mission COLLATE Latin1_General_100_BIN2 = ?)
                      AND (? = '' OR priority COLLATE Latin1_General_100_BIN2 = ?)
                      AND (? = '' OR CHARINDEX(?, LOWER(candidate_id) COLLATE Latin1_General_100_BIN2) > 0)
                    ORDER BY CASE WHEN priority = 'high priority' THEN 0 ELSE 1 END,
                             score DESC, candidate_id COLLATE Latin1_General_100_BIN2, mission
                    OFFSET ? ROWS FETCH NEXT ? ROWS ONLY
                    """,
                    release, mission, mission, priority, priority, search, search, offset, limit,
                )
                return [json.loads(row[0]) for row in cursor.fetchall()]
    except (pyodbc.Error, ValueError, OSError) as error:
        raise CatalogUnavailable(f"{type(error).__name__} [{sql_state(error)}]") from error
