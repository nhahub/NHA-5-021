"""Serve the versioned project catalog from Azure SQL using the app's managed identity."""
import json
import re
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


def search_sql_catalog(server, release, search, mission, priority, *, limit=40, offset=0):
    """Query the same catalog release and return the same records as the file backend."""
    try:
        import pyodbc
    except ImportError as error:
        raise CatalogUnavailable("SQL driver unavailable") from error
    try:
        with closing(connect(server)) as connection:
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
        raise CatalogUnavailable(type(error).__name__) from error
