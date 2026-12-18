"""SQLite repository layer (stdlib sqlite3, WAL). Schema follows docs/PROPOSAL.md section 4."""

from __future__ import annotations

import contextlib
import json
import sqlite3
import threading
import time
from collections import deque
from collections.abc import Iterable, Sequence
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS shoppers(
  shopper_id TEXT PRIMARY KEY, name TEXT, persona TEXT, segment TEXT,
  is_demo_user INTEGER NOT NULL DEFAULT 1, created_at REAL, device_pref TEXT, persona_key TEXT);
CREATE TABLE IF NOT EXISTS orders(
  order_id TEXT PRIMARY KEY, shopper_id TEXT, retailer_id TEXT, vertical TEXT, basket_value REAL,
  n_items INTEGER, item_categories TEXT, device TEXT, local_hour INTEGER, weekday INTEGER,
  is_time_travel INTEGER DEFAULT 0, source TEXT, segment TEXT, created_at REAL);
CREATE INDEX IF NOT EXISTS ix_orders_shopper ON orders(shopper_id, created_at);
CREATE TABLE IF NOT EXISTS offers(
  offer_id TEXT PRIMARY KEY, spec TEXT, launched_at REAL, active INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS retailer_settings(retailer_id TEXT PRIMARY KEY, spec TEXT);
CREATE TABLE IF NOT EXISTS advertiser_budget(
  advertiser_id TEXT, day TEXT, budget REAL, spent REAL, PRIMARY KEY(advertiser_id, day));
CREATE TABLE IF NOT EXISTS decisions(
  decision_id TEXT PRIMARY KEY, order_id TEXT, shopper_id TEXT, policy TEXT, policy_version TEXT,
  chosen_offer_id TEXT, p_accept REAL, p_std REAL, expected_value REAL, propensity REAL,
  explore INTEGER, fallback_used INTEGER, candidates TEXT, latency_ms REAL, source TEXT,
  rule_version TEXT, n_eligible INTEGER, segment TEXT, device TEXT, vertical TEXT,
  local_hour INTEGER, created_at REAL, seq INTEGER, logged_at REAL,
  placement TEXT DEFAULT 'confirmation', session_id TEXT, tier TEXT DEFAULT 'primary');
CREATE INDEX IF NOT EXISTS ix_dec_logged ON decisions(logged_at);
CREATE INDEX IF NOT EXISTS ix_dec_time ON decisions(created_at);
CREATE INDEX IF NOT EXISTS ix_dec_shopper ON decisions(shopper_id, created_at);
CREATE INDEX IF NOT EXISTS ix_dec_src ON decisions(source, policy);
CREATE TABLE IF NOT EXISTS feedback(
  decision_id TEXT PRIMARY KEY, outcome TEXT, reward REAL, offer_id TEXT, created_at REAL);
CREATE TABLE IF NOT EXISTS exposures(shopper_id TEXT, offer_id TEXT, shown_at REAL);
CREATE INDEX IF NOT EXISTS ix_exp_shopper ON exposures(shopper_id, shown_at);
CREATE TABLE IF NOT EXISTS shopper_affinity(
  shopper_id TEXT, key TEXT, value REAL, PRIMARY KEY(shopper_id, key));
CREATE TABLE IF NOT EXISTS model_state(
  policy TEXT PRIMARY KEY, version TEXT, blob BLOB, n_updates INTEGER, updated_at REAL);
CREATE TABLE IF NOT EXISTS events(
  id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT, payload TEXT, created_at REAL, seq INTEGER);
CREATE TABLE IF NOT EXISTS sim_truth(
  decision_id TEXT PRIMARY KEY, p_true REAL, oracle_ev REAL, chosen_true_ev REAL, rule_version TEXT);
"""


# Version 1 is the base SCHEMA (CREATE IF NOT EXISTS). Later versions alter existing databases.
MIGRATIONS: list[tuple[int, list[str]]] = [
    (1, []),
    (
        2,
        [
            "ALTER TABLE decisions ADD COLUMN placement TEXT DEFAULT 'confirmation'",
            "ALTER TABLE decisions ADD COLUMN session_id TEXT",
        ],
    ),
    (3, ["ALTER TABLE decisions ADD COLUMN tier TEXT DEFAULT 'primary'"]),
    (
        4,
        [
            "CREATE TABLE IF NOT EXISTS idempotency("
            "key TEXT PRIMARY KEY, response TEXT, created_at REAL)"
        ],
    ),
]


class Database:
    BUSY_MS = 100
    _retry_at: float = 0.0
    RETRY_AFTER_S = 1.0  # after a failed write, skip the disk for this long (writes are deferred)

    def write_or_defer(self, stmts: Iterable[tuple[str, Sequence[Any]]]) -> bool:
        """Apply log writes; if the database is locked or unavailable keep them in a bounded
        in-memory backlog and replay them (oldest first) on the next successful write.
        Returns True when everything, including earlier backlog, is on disk."""
        batch = list(stmts)
        with self.lock:
            backlog = list(self.pending)
            if backlog and time.monotonic() < self._retry_at and batch:
                self._defer(batch)
                return False
            try:
                for sql, params in [*backlog, *batch]:
                    self.conn.execute(sql, params)
                self.conn.commit()
                self.pending.clear()
                return True
            except sqlite3.OperationalError:  # locked, disk full, file gone: try again later
                self._rollback()
                self._retry_at = time.monotonic() + self.RETRY_AFTER_S
                self._defer(batch)
                return False
            except sqlite3.Error:  # a statement that can never succeed must not block the rest
                self._rollback()
                self.dropped_total += len(batch)
                return False

    def _rollback(self) -> None:
        with contextlib.suppress(sqlite3.Error):
            self.conn.rollback()

    def _defer(self, batch: list[tuple[str, Sequence[Any]]]) -> None:
        for item in batch:
            if len(self.pending) == self.pending.maxlen:
                self.dropped_total += 1
            self.pending.append(item)
        self.deferred_total += len(batch)

    def flush_pending(self) -> bool:
        return self.write_or_defer([])

    def __init__(self, path: str = ":memory:") -> None:
        self.path = path
        self.conn = sqlite3.connect(path, check_same_thread=False, timeout=5.0)
        self.conn.row_factory = sqlite3.Row
        self.lock = threading.RLock()
        self.pending: deque[tuple[str, Sequence[Any]]] = deque(maxlen=50_000)
        self.deferred_total = 0  # writes that could not be applied immediately
        self.dropped_total = 0  # writes lost because the backlog overflowed
        with self.lock:
            if path != ":memory:":
                self.conn.execute("PRAGMA journal_mode=WAL")
                self.conn.execute("PRAGMA synchronous=NORMAL")
            self.conn.executescript(SCHEMA)
            self._migrate()
            # a locked database must not stall checkout: fail fast and defer the write instead
            self.conn.execute(f"PRAGMA busy_timeout={self.BUSY_MS}")
        self._seq = 0

    def _migrate(self) -> None:
        """Apply pending migrations, each in one explicit transaction, tracked by user_version."""
        cur = int(self.conn.execute("PRAGMA user_version").fetchone()[0])
        if cur == 0:  # a database created before versioning: detect what it already has
            cols = {r[1] for r in self.conn.execute("PRAGMA table_info(decisions)")}
            cur = 3 if "tier" in cols else (2 if "placement" in cols else 1)
        for version, stmts in MIGRATIONS:
            if version <= cur:
                continue
            try:
                self.conn.execute("BEGIN")
                for sql in stmts:
                    self.conn.execute(sql)
                self.conn.execute(f"PRAGMA user_version = {version}")
                self.conn.execute("COMMIT")
            except Exception:
                self.conn.execute("ROLLBACK")
                raise
        self.conn.commit()

    def schema_version(self) -> int:
        with self.lock:
            return int(self.conn.execute("PRAGMA user_version").fetchone()[0])

    def next_seq(self) -> int:
        with self.lock:
            self._seq += 1
            return self._seq

    def exec(self, sql: str, params: Sequence[Any] = ()) -> None:
        with self.lock:
            self.conn.execute(sql, params)
            self.conn.commit()

    def execmany(self, stmts: Iterable[tuple[str, Sequence[Any]]]) -> None:
        with self.lock:
            for sql, params in stmts:
                self.conn.execute(sql, params)
            self.conn.commit()

    def query(self, sql: str, params: Sequence[Any] = ()) -> list[dict[str, Any]]:
        with self.lock:
            cur = self.conn.execute(sql, params)
            return [dict(r) for r in cur.fetchall()]

    def one(self, sql: str, params: Sequence[Any] = ()) -> dict[str, Any] | None:
        rows = self.query(sql, params)
        return rows[0] if rows else None

    def close(self) -> None:
        with self.lock:
            self.conn.close()


class SqliteSink:
    """DecisionSink writing to SQLite. Exposure rows are written with the decision."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def log_order(self, row: dict[str, Any]) -> None:
        self.db.write_or_defer(
            [
                self._order_stmt(row),
            ]
        )

    @staticmethod
    def _order_stmt(row: dict[str, Any]) -> tuple[str, Sequence[Any]]:
        return (
            "INSERT OR IGNORE INTO orders(order_id, shopper_id, retailer_id, vertical, basket_value,"
            " n_items, item_categories, device, local_hour, weekday, is_time_travel, source, segment,"
            " created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                row["order_id"],
                row["shopper_id"],
                row["retailer_id"],
                row["vertical"],
                row["basket_value"],
                row["n_items"],
                json.dumps(row["item_categories"]),
                row["device"],
                row["local_hour"],
                row["weekday"],
                int(row.get("is_time_travel", False)),
                row["source"],
                row["segment"],
                row["ts"],
            ),
        )

    def log_decision(self, row: dict[str, Any]) -> None:
        stmts: list[tuple[str, Sequence[Any]]] = [
            (
                "INSERT OR IGNORE INTO decisions(decision_id, order_id, shopper_id, policy,"
                " policy_version, chosen_offer_id, p_accept, p_std, expected_value, propensity,"
                " explore, fallback_used, candidates, latency_ms, source, rule_version, n_eligible,"
                " segment, device, vertical, local_hour, created_at, seq, logged_at, placement, session_id, tier)"
                " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    row["decision_id"],
                    row["order_id"],
                    row["shopper_id"],
                    row["policy"],
                    row["policy_version"],
                    row["chosen_offer_id"],
                    row["p_accept"],
                    row["p_std"],
                    row["expected_value"],
                    row["propensity"],
                    int(row["explore"]),
                    int(row["fallback_used"]),
                    json.dumps(row["candidates"]),
                    row["latency_ms"],
                    row["source"],
                    row["rule_version"],
                    row["n_eligible"],
                    row["segment"],
                    row["device"],
                    row["vertical"],
                    row["local_hour"],
                    row["ts"],
                    self.db.next_seq(),
                    time.time(),
                    row.get("placement", "confirmation"),
                    row.get("session_id"),
                    row.get("tier", "primary"),
                ),
            )
        ]
        if row["chosen_offer_id"]:
            stmts.append(
                (
                    "INSERT INTO exposures(shopper_id, offer_id, shown_at) VALUES(?,?,?)",
                    (row["shopper_id"], row["chosen_offer_id"], row["ts"]),
                )
            )
        self.db.write_or_defer(stmts)

    def log_feedback(self, row: dict[str, Any]) -> None:
        self.db.write_or_defer(
            [
                (
                    "INSERT OR IGNORE INTO feedback(decision_id, outcome, reward, offer_id, created_at)"
                    " VALUES(?,?,?,?,?)",
                    (
                        row["decision_id"],
                        row["outcome"],
                        row["reward"],
                        row.get("offer_id"),
                        row["ts"],
                    ),
                )
            ]
        )

    # ---- extra writes used by the service layer
    def save_affinity(self, shopper_id: str, aff: dict[str, float]) -> None:
        self.db.write_or_defer(
            (
                "INSERT INTO shopper_affinity(shopper_id, key, value) VALUES(?,?,?)"
                " ON CONFLICT(shopper_id, key) DO UPDATE SET value=excluded.value",
                (shopper_id, k, v),
            )
            for k, v in aff.items()
        )

    def book_spend(self, advertiser: str, day: str, budget: float, spent: float) -> None:
        self.db.write_or_defer(
            [
                (
                    "INSERT INTO advertiser_budget(advertiser_id, day, budget, spent) VALUES(?,?,?,?)"
                    " ON CONFLICT(advertiser_id, day) DO UPDATE SET spent=excluded.spent",
                    (advertiser, day, budget, spent),
                )
            ]
        )

    def event(self, kind: str, payload: dict[str, Any]) -> None:
        self.db.write_or_defer(
            [
                (
                    "INSERT INTO events(kind, payload, created_at, seq) VALUES(?,?,?,?)",
                    (kind, json.dumps(payload), time.time(), self.db.next_seq()),
                )
            ]
        )
