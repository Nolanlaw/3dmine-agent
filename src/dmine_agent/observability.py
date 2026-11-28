"""Local OTLP/JSON traces and a concurrency-safe half-open circuit breaker."""

from collections import deque
from contextlib import contextmanager
from contextvars import ContextVar
from enum import StrEnum
from math import isfinite
import re
from secrets import token_hex
from threading import Lock
from time import monotonic, time_ns


SPAN_NAMES = ("mcp.request", "camel.compile", "ledger.fence", "tier.dispatch", "l0.verify", "twin.commit")
_TRACEPARENT = re.compile(r"00-([a-f0-9]{32})-([a-f0-9]{16})-([a-f0-9]{2})")
request_traceparent = ContextVar("request_traceparent", default=None)


def parse_traceparent(header):
    match = _TRACEPARENT.fullmatch(header) if isinstance(header, str) else None
    if match:
        trace_id, parent_id, flags = match.groups()
        if int(trace_id, 16) and int(parent_id, 16):
            return trace_id, parent_id, int(flags, 16) & 1
    return token_hex(16), None, 1


def _attribute(key, value):
    if type(value) is bool:
        typed = {"boolValue": value}
    elif type(value) is int:
        typed = {"intValue": str(value)}
    else:
        typed = {"stringValue": str(value)}
    return {"key": key, "value": typed}


class Trace:
    def __init__(self, header=None):
        self.trace_id, self.parent_id, self.flags = parse_traceparent(header)
        self.spans = []
        self._active = []

    @property
    def traceparent(self):
        parent = self._active[-1]["spanId"] if self._active else self.spans[0]["spanId"]
        return f"00-{self.trace_id}-{parent}-{self.flags:02x}"

    @contextmanager
    def span(self, name, **attributes):
        if name not in SPAN_NAMES:
            raise ValueError("unregistered trace span")
        span = {"name": name, "traceId": self.trace_id, "spanId": token_hex(8), "flags": self.flags,
                "kind": 2 if name == "mcp.request" else 1, "startTimeUnixNano": str(time_ns()),
                "attributes": [_attribute(k, v) for k, v in attributes.items()]}
        parent = self._active[-1]["spanId"] if self._active else self.parent_id
        if parent:
            span["parentSpanId"] = parent
        self.spans.append(span)
        self._active.append(span)
        try:
            yield span
        except BaseException:
            span["status"] = {"code": 2}
            raise
        else:
            span.setdefault("status", {"code": 1})
        finally:
            span["endTimeUnixNano"] = str(max(time_ns(), int(span["startTimeUnixNano"])))
            self._active.pop()


class TraceBuffer:
    def __init__(self, max_traces=64):
        self._traces = deque(maxlen=max_traces)
        self._lock = Lock()

    def record(self, trace):
        with self._lock:
            self._traces.append(trace.spans)

    def export(self):
        from copy import deepcopy

        with self._lock:
            spans = deepcopy([span for trace in self._traces for span in trace])
        return {"resourceSpans": [{
            "resource": {"attributes": [_attribute("service.name", "3dmine-agent")]},
            "scopeSpans": [{"scope": {"name": "dmine_agent"}, "spans": spans}],
        }]}


class CircuitState(StrEnum):
    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"


class CircuitOpen(RuntimeError):
    pass


class CircuitBreaker:
    """Use the transport's real timeout. Invalidate its connection before re-admission."""

    def __init__(self, threshold=3, cooldown=5.0, *, clock=monotonic):
        if type(threshold) is not int or threshold < 1 or not isfinite(cooldown) or cooldown <= 0:
            raise ValueError("positive threshold and finite cooldown required")
        self.threshold, self.cooldown, self._clock = threshold, cooldown, clock
        self._lock = Lock()
        self._state = CircuitState.CLOSED
        self._failures = self._epoch = 0
        self._retry_at = 0

    @property
    def state(self):
        with self._lock:
            return self._state

    def _admit(self):
        with self._lock:
            if self._state == CircuitState.OPEN and self._clock() >= self._retry_at:
                self._state = CircuitState.HALF_OPEN
            elif self._state != CircuitState.CLOSED:
                raise CircuitOpen(self._state.value)
            return self._epoch, self._state == CircuitState.HALF_OPEN

    def _finish(self, ticket, failed):
        epoch, probe = ticket
        with self._lock:
            if epoch != self._epoch:
                return
            self._failures = self._failures + 1 if failed else 0
            if failed and (probe or self._failures >= self.threshold):
                self._state = CircuitState.OPEN
                self._epoch += 1
                self._retry_at = self._clock() + self.cooldown
            elif probe:
                self._state = CircuitState.CLOSED

    def call(self, action, *, invalidate=None, is_failure=lambda _: False,
             transport_errors=(OSError,)):
        ticket = self._admit()
        failed = False
        try:
            response = action()
            failed = is_failure(response)
            return response
        except transport_errors:
            failed = True
            raise
        except BaseException:
            # An aborted probe supplies no recovery evidence.
            failed = ticket[1]
            raise
        finally:
            try:
                if failed and invalidate is not None:
                    invalidate()
            finally:
                self._finish(ticket, failed)
