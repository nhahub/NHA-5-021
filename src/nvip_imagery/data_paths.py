"""Resolve immutable historical catalogue paths after the medallion migration.

Catalogue bytes and their audit/model SHA-256 references remain unchanged.
New producers write the physical paths; old records use these explicit aliases.
No symlinks, copies, traversal or fallback to the retired directories are used.
"""
from pathlib import Path, PurePosixPath

ALIASES = {
    "data/Imagery_Data/raw": "data/Imagery_Data/bronze/raw",
    "data/Imagery_Data/processed": "data/Imagery_Data/silver/processed",
    "data/Imagery_Data/catalogs": "data/Imagery_Data/gold/catalogs",
}


def resolve_data_path(root, value):
    value = str(value).replace("\\", "/")
    if PurePosixPath(value).is_absolute() or ":" in value or ".." in value.split("/"):
        raise ValueError("Expected a repository-relative data path")
    for old, new in ALIASES.items():
        if value == old or value.startswith(old + "/"):
            value = new + value[len(old):]
            break
    root = Path(root).resolve()
    result = (root / value).resolve()
    if not result.is_relative_to(root):
        raise ValueError("Data path leaves the repository")
    return result
