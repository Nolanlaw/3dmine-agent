"""Typed ports for read-only L0 and future fenced native adapters."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Mapping, Protocol


class Route(StrEnum):
    L0 = "L0_HEADLESS"
    L1 = "L1_NATIVE_API"
    L2 = "L2_PY27"
    L3 = "L3_UI_AUTOMATION"


@dataclass(frozen=True)
class Dispatch:
    operation_id: str
    expected_generation: int
    node_id: str
    route: Route
    operation: str
    inputs: Mapping[str, object]
    checks: Mapping[str, object]


class ReadExecutor(Protocol):
    route: Route

    def execute(self, request: Dispatch) -> Mapping[str, object]: ...


class NativeExecutor(ReadExecutor, Protocol):
    """Native writes additionally require dispatch fencing and outcome evidence."""

    def observe_outcome(self, operation_id: str) -> Mapping[str, object]: ...

    def fence_session(self, session_id: str) -> None: ...
