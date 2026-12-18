"""Regenerate the measured block of docs/RESULTS.md from reports/*.md and reports/abtest.json.

    python backend/scripts/build_results.py

Run `make results` to rerun the 5-seed experiments first. Nothing here invents numbers: every
table is copied from a report written by the script named in that report's header.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from statistics import median

from tme.config import repo_root

BEGIN, END = "<!-- BEGIN GENERATED (backend/scripts/build_results.py) -->", "<!-- END GENERATED -->"


def body(name: str, shift: int = 2) -> str:
    """Report text with its title dropped and headings pushed down `shift` levels."""
    text = (repo_root() / "reports" / name).read_text()
    lines = text.splitlines()[1:]
    out = [re.sub(r"^(#+)", lambda m: "#" * (len(m.group(1)) + shift), ln) for ln in lines]
    return "\n".join(out).strip()


def abtest_section() -> str:
    d = json.loads((repo_root() / "reports" / "abtest.json").read_text())
    rows = [
        f"| Scenario | Verdicts over {len(d['seeds'])} seeds | Median stop (checkouts) |",
        "|---|---|---|",
    ]
    for name, runs in d["scenarios"].items():
        c = Counter(r["verdict"] for r in runs)
        verdicts = ", ".join(f"{k} x{v}" for k, v in sorted(c.items()))
        rows.append(f"| {name} | {verdicts} | {int(median(r['stopped_at'] for r in runs)):,} |")
    return (
        "### Sequential A/B tests\n\n"
        f"`python backend/scripts/run_abtest.py --n-max {d['n_max']}`. Two engines see the same\n"
        "shoppers and learn from their own traffic. The mSPRT p-value is always valid, so the test\n"
        "is checked every 250 checkouts and stops early; guardrails (dismiss rate, show-nothing rate,\n"
        f"p95 latency) can veto a win. Max sample per run: {d['n_max']:,} checkouts.\n\n"
        + "\n".join(rows)
    )


def main() -> None:
    root = repo_root()
    block = "\n\n".join(
        [
            "### Models, network learning, consent, creative optimization\n\n" + body("phase4.md"),
            "### Funnel: placements, sequencing, abandonment guardrail\n\n" + body("funnel.md"),
            abtest_section(),
            "### GBM against logistic regression\n\n" + body("gbm_vs_lr.md"),
            "### Logistic model calibration\n\n" + body("lr_calibration.md"),
        ]
    )
    p = root / "docs" / "RESULTS.md"
    s = p.read_text()
    i, j = s.index(BEGIN) + len(BEGIN), s.index(END)
    p.write_text(s[:i] + "\n\n" + block + "\n\n" + s[j:])


if __name__ == "__main__":
    main()
