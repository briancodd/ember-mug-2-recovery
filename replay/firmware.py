"""Load exactly one local, pre-existing application image for offline emulation."""

from hashlib import sha256
from pathlib import Path
import os

EXPECTED = "d6065c282d46c4685bdf6142dea78514eee15d7fd49a7bd8726ca8553380e873"


def load_application():
    if not __debug__:
        raise SystemExit("Run without -O so the experiment assertions are enabled.")
    path = os.environ.get("EMBER_APPLICATION")
    if not path:
        raise SystemExit(
            "Set EMBER_APPLICATION to an existing local v406 application file. See replay/README.md."
        )
    p = Path(path).expanduser().resolve()
    if not p.is_file() or p.stat().st_size != 104720:
        raise SystemExit("Expected a 104,720-byte application image.")
    image = p.read_bytes()
    if sha256(image).hexdigest() != EXPECTED:
        raise SystemExit(
            "Unexpected application hash. These tests use fixed v406 addresses."
        )
    return image
