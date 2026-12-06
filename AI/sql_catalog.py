"""Serve the versioned project catalog from Azure SQL using the app's managed identity."""
import json
import re
import time
from contextlib import closing


def connect(server, *, interactive=False):
    import pyodbc

    if not re.fullmatch(r"[a-z0-9-]+\.database\.windows\.net", server):
        raise ValueError("Expected the Azure SQL logical server's full DNS name")
    authentication = "ActiveDirectoryInteractive" if interactive else "ActiveDirectoryMsi"
    return pyodbc.connect(
        "Driver={ODBC Driver 18 for SQL Server};"
        f"Server=tcp:{server},1433;Database=NASA_DB;Authentication={authentication};"
        "Encrypt=yes;TrustServerCertificate=no;LongAsMax=yes;",
        timeout=8,
    )


class CatalogUnavailable(Exception):
    pass


def sql_state(error):
    state = error.args[0] if error.args else None
    return state if isinstance(state, str) and re.fullmatch(r"[A-Z0-9]{5}", state) else "unknown"


def catalog_connection(server, driver):
    # Retry only connection establishment. A resuming serverless database may
    # initially refuse a login. Permanent authentication failures surface immediately.
    for attempt in range(3):
        try:
            return connect(server)
        except driver.Error as error:
            transient = sql_state(error) in {"08001", "08S01", "HYT00", "HYT01"}
            transient |= any("(40613)" in str(detail) for detail in error.args[1:])
            if not transient or attempt == 2:
                raise
            time.sleep(1 + attempt)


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
