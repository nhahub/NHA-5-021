from contextlib import closing, contextmanager
import os

from .sql_catalog import connect


def uses_app_identity():
    return bool(os.environ.get("NVIP_SQL_SERVER") and not os.environ.get("NVIP_SQL_CONNECTION_STRING"))


@contextmanager
def app_cursor():
    with closing(connect(os.environ["NVIP_SQL_SERVER"])) as db, db, closing(db.cursor()) as cursor:
        db.timeout = 12
        yield cursor


def get_connection():
    connection_string = os.getenv("NVIP_SQL_CONNECTION_STRING")
    if not connection_string:
        raise RuntimeError("NVIP_SQL_CONNECTION_STRING is not configured.")

    try:
        import pyodbc

        return pyodbc.connect(connection_string, timeout=5)
    except ImportError as exc:
        raise RuntimeError("pyodbc is required for database connectivity.") from exc
    except pyodbc.Error as exc:
        raise RuntimeError("Could not connect to the database.") from exc


def is_integrity_error(error):
    """Return whether an exception is a pyodbc integrity error, if available."""
    try:
        import pyodbc
    except ImportError:
        return False
    return isinstance(error, pyodbc.IntegrityError)
