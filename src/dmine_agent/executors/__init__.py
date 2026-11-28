"""Ports for future executors. Wave 1 only registers L0 handlers."""

from typing import Protocol


class ExecutionPort(Protocol):
    def dispatch(self, operation_id: str, operation: str, inputs: dict) -> dict: ...
    def reconcile(self, operation_id: str) -> dict: ...

