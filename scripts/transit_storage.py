"""Publish predictions only after the complete archive passes its checksum."""
from tempfile import NamedTemporaryFile
from pathlib import Path
from zipfile import ZipFile
import numpy as np


def save_predictions(path, **values):
    path = Path(path)
    temp = NamedTemporaryFile(dir=path.parent, prefix=path.name, suffix=".partial", delete=False)
    pending = Path(temp.name)
    try:
        with temp:
            np.savez(temp, **values)
        with ZipFile(pending) as archive:
            if archive.testzip() is not None:
                raise ValueError("Prediction checksum failed")
        pending.replace(path)
    finally:
        pending.unlink(missing_ok=True)
