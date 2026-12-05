"""Tell the update guard that this version of the desktop starts and stays up."""
import os
from pathlib import Path
import tempfile

PROJECT = Path(__file__).resolve().parents[1]
# Seconds the desktop must be on screen before an update counts as working.
DELAY_MS = 30_000


def confirm(home=None, project=PROJECT):
    """Write the running revision to ~/.local/state/kaderos/healthy; never raises."""
    try:
        revision = (project / ".revision").read_text()[:100].strip()
        if not revision:
            return False
        folder = Path(home or Path.home()) / ".local/state/kaderos"
        folder.mkdir(parents=True, exist_ok=True)
        fd, name = tempfile.mkstemp(prefix=".healthy-", dir=folder)
        with os.fdopen(fd, "w") as stream:
            stream.write(revision + "\n")
        os.replace(name, folder / "healthy")
        return True
    except OSError:
        return False
