"""Use trusted App Service settings, never a caller-supplied hostname."""
from datetime import datetime, timezone
import os


def test_site():
    return os.getenv("WEBSITE_SITE_NAME", "").lower() == "nvip-test-lab"


def database_name():
    if test_site():
        return "NVIP_TestLab"
    # Never let a request select a database. Keep one writer through quota renewal.
    if (os.getenv("WEBSITE_SITE_NAME", "").lower() == "ai-in-space"
            and os.getenv("NVIP_SQL_SERVER") == "depiserver5645.database.windows.net"
            and os.getenv("NVIP_SQL_RECOVERY") == "NASA_DB_Review"):
        return "NASA_DB_Review"
    return "NASA_DB"


def quota_pause():
    # The deployment identifier and date scope this outage to one quota window.
    return (os.getenv("WEBSITE_SITE_NAME", "").lower() == "ai-in-space"
            and os.getenv("NVIP_SQL_SERVER") == "depiserver5645.database.windows.net"
            and database_name() == "NASA_DB"
            and datetime.now(timezone.utc) < datetime(2027, 1, 1, tzinfo=timezone.utc))
