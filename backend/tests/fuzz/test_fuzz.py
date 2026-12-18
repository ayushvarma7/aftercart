"""Schema-driven fuzzing of the public API (schemathesis). Property: no input causes a 5xx."""

from __future__ import annotations

import os
import tempfile

import pytest
import schemathesis
from hypothesis import HealthCheck, settings
from schemathesis.checks import not_a_server_error

from tme.config import data_dir

pytestmark = [
    pytest.mark.fuzz,
    pytest.mark.skipif(
        not (data_dir() / "processed" / "personas.json").exists(), reason="run `make data` first"
    ),
]

from tme.api.app import create_app  # noqa: E402

# the limiter is read when the app is built; restore the variable so other tests are unaffected
_prev = os.environ.get("TME_RATE_LIMIT")
os.environ["TME_RATE_LIMIT"] = "0"
try:
    app = create_app(db_path=os.path.join(tempfile.mkdtemp(), "fuzz.db"))
finally:
    if _prev is None:
        os.environ.pop("TME_RATE_LIMIT")
    else:
        os.environ["TME_RATE_LIMIT"] = _prev
schema = schemathesis.openapi.from_asgi("/openapi.json", app)
# the SSE stream never ends and the simulator control plane is not part of the public surface
schema = schema.exclude(path_regex=r"/metrics/stream|/sim/|/admin/")


@schema.parametrize()
@settings(max_examples=25, deadline=None, suppress_health_check=list(HealthCheck))
def test_no_server_errors(case: schemathesis.Case) -> None:
    case.call_and_validate(checks=[not_a_server_error])
