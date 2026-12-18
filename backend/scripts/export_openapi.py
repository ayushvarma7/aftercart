"""Export the FastAPI OpenAPI schema for the generated TypeScript client.

python scripts/export_openapi.py [path]
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

from tme.api.app import create_app
from tme.api.service import Service
from tme.config import repo_root

DEFAULT = repo_root() / "web" / "src" / "api" / "openapi.json"


def schema() -> dict[str, object]:
    with tempfile.TemporaryDirectory() as d:
        return create_app(Service(str(Path(d) / "x.db"))).openapi()


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT
    out.write_text(json.dumps(schema(), indent=1, sort_keys=True) + "\n")
    print(f"wrote {out}")
