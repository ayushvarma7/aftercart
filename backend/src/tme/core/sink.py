"""Where decisions and feedback are logged. SQLite in the service, memory in the simulator."""

from __future__ import annotations

from typing import Any, Protocol


class DecisionSink(Protocol):
    def log_order(self, row: dict[str, Any]) -> None: ...
    def log_decision(self, row: dict[str, Any]) -> None: ...
    def log_feedback(self, row: dict[str, Any]) -> None: ...


class NullSink:
    def log_order(self, row: dict[str, Any]) -> None:
        pass

    def log_decision(self, row: dict[str, Any]) -> None:
        pass

    def log_feedback(self, row: dict[str, Any]) -> None:
        pass


class MemorySink:
    def __init__(self) -> None:
        self.orders: list[dict[str, Any]] = []
        self.decisions: list[dict[str, Any]] = []
        self.feedback: list[dict[str, Any]] = []

    def log_order(self, row: dict[str, Any]) -> None:
        self.orders.append(row)

    def log_decision(self, row: dict[str, Any]) -> None:
        self.decisions.append(row)

    def log_feedback(self, row: dict[str, Any]) -> None:
        self.feedback.append(row)
