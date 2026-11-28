"""Bounded, process-bound transport for the local VisualMine bridge."""

import ctypes as C
from ctypes import wintypes as W
from dataclasses import dataclass
from enum import IntEnum
from math import ceil, isfinite
import os
from struct import Struct
from time import monotonic, sleep

from .private_desktop import _api

_MAGIC = 0x324D4441
_REQUEST = Struct("<IIQ64s")
_REPLY = Struct("<IIQQII512s")
_INVALID_HANDLE = C.c_void_p(-1).value


class Action(IntEnum):
    INSPECT = 1
    PROBE = 2
    OPEN = 3
    ZOOM_BACK = 4
    TEST_MODAL = 5
    CLOSE_TEST_MODAL = 6
    CAPTURE = 7
    SHORT_ZOOM = 8
    FIT_WORLD = 9
    SOLID_GEOMETRY = 10
    TOPIC_COMMAND = 11
    TOPIC_GEOMETRY = 12
    BLOCK_REPORT = 13
    SAVE_TOPIC_STRINGS = 14
    RUN_COMMAND = 15
    SAVE_ACTIVE = 16
    INVENTORY = 17
    DIRECT_RESERVES = 18
    RESERVE_CELLS = 19
    RUN_DRAFT_COMMAND = 20


class Status(IntEnum):
    OK = 0
    INVALID = 1
    BUSY = 2
    STALE_UI_REVISION = 3
    MODAL_INTERCEPTED = 4
    UNSUPPORTED = 5
    FAILED = 6
    OUTCOME_UNKNOWN = 7
    POLICY_RESTRICTED_DISCOVERY_ONLY = 8


@dataclass(frozen=True)
class BridgeReply:
    status: Status
    revision: int
    window: int
    ui_thread: int
    flags: int
    title: str

    @property
    def modal(self):
        return bool(self.flags & 1)

    @property
    def draft(self):
        return bool(self.flags & 4)


class _Overlapped(C.Structure):
    _fields_ = [("internal", C.c_size_t), ("internal_high", C.c_size_t),
                ("offset", W.DWORD), ("offset_high", W.DWORD), ("event", W.HANDLE)]


class NativePipeClient:
    def __init__(self, pid, *, timeout=15):
        if os.name != "nt":
            raise OSError("VisualMine named pipes require Windows")
        if type(pid) is not int or not 1 <= pid <= 0xffffffff:
            raise ValueError("invalid VisualMine PID")
        if not isfinite(timeout) or not 0 < timeout <= 60:
            raise ValueError("pipe timeout must be between 0 and 60 seconds")
        self.pid = pid
        self.timeout = timeout
        self.name = "\\\\.\\pipe\\dmine_bridge_" + str(pid)
        kernel = C.WinDLL("kernel32", use_last_error=True)
        overlap = C.POINTER(_Overlapped)
        self._open = _api(kernel, "CreateFileW", W.HANDLE, W.LPCWSTR, W.DWORD, W.DWORD,
                          W.LPVOID, W.DWORD, W.DWORD, W.HANDLE)
        self._read = _api(kernel, "ReadFile", W.BOOL, W.HANDLE, W.LPVOID, W.DWORD, C.POINTER(W.DWORD), overlap)
        self._write = _api(kernel, "WriteFile", W.BOOL, W.HANDLE, W.LPVOID, W.DWORD, C.POINTER(W.DWORD), overlap)
        self._owner = _api(kernel, "GetNamedPipeServerProcessId", W.BOOL, W.HANDLE, C.POINTER(W.ULONG))
        self._event = _api(kernel, "CreateEventW", W.HANDLE, W.LPVOID, W.BOOL, W.BOOL, W.LPCWSTR)
        self._wait = _api(kernel, "WaitForSingleObject", W.DWORD, W.HANDLE, W.DWORD)
        self._cancel = _api(kernel, "CancelIoEx", W.BOOL, W.HANDLE, overlap)
        self._result = _api(kernel, "GetOverlappedResult", W.BOOL, W.HANDLE, overlap, C.POINTER(W.DWORD), W.BOOL)
        self._close = _api(kernel, "CloseHandle", W.BOOL, W.HANDLE)

    def _connect(self, deadline):
        while True:
            # SYNCHRONIZE and individual data rights avoid granting the client
            # FILE_CREATE_PIPE_INSTANCE through GENERIC_WRITE on a pipe.
            handle = self._open(self.name, 0x100003, 0, None, 3, 0x40000000, None)
            if handle != _INVALID_HANDLE:
                return handle
            error = C.get_last_error()
            if error not in {2, 231}:
                raise C.WinError(error)
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise TimeoutError(f"bridge pipe for PID {self.pid} was not available")
            sleep(min(.05, remaining))

    def _transfer(self, handle, call, buffer, size, deadline):
        event = self._event(None, True, False, None)
        if not event:
            raise C.WinError(C.get_last_error())
        request = _Overlapped(event=event)
        count = W.DWORD()
        try:
            if not call(handle, buffer, size, C.byref(count), C.byref(request)):
                error = C.get_last_error()
                if error != 997:  # ERROR_IO_PENDING
                    raise C.WinError(error)
                milliseconds = max(0, ceil((deadline - monotonic()) * 1000))
                wait = self._wait(event, milliseconds)
                if wait != 0:
                    error = C.get_last_error()
                    self._cancel(handle, C.byref(request))
                    # The kernel can still access request and buffer after CancelIoEx.
                    self._result(handle, C.byref(request), C.byref(count), True)
                    if wait == 258:
                        raise TimeoutError("bridge I/O deadline expired")
                    raise C.WinError(error)
                if not self._result(handle, C.byref(request), C.byref(count), False):
                    raise C.WinError(C.get_last_error())
            if count.value != size:
                raise OSError("incomplete bridge frame")
        finally:
            self._close(event)

    def call(self, action: Action, revision=0, argument="") -> BridgeReply:
        argument = argument.encode("ascii")
        if len(argument) > 63 or b"\0" in argument or not isinstance(action, Action):
            raise ValueError("invalid bridge request")
        request = C.create_string_buffer(_REQUEST.pack(_MAGIC, action, revision, argument))
        response = C.create_string_buffer(_REPLY.size)
        deadline = monotonic() + self.timeout
        handle = self._connect(deadline)
        try:
            pid = W.ULONG()
            if not self._owner(handle, C.byref(pid)) or pid.value != self.pid:
                raise PermissionError("bridge pipe does not belong to the owned process")
            self._transfer(handle, self._write, request, _REQUEST.size, deadline)
            self._transfer(handle, self._read, response, _REPLY.size, deadline)
        finally:
            self._close(handle)
        magic, status, revision, window, thread, flags, title = _REPLY.unpack(response.raw)
        if magic != _MAGIC or not revision or not window or not thread:
            raise OSError("invalid bridge reply")
        try:
            return BridgeReply(Status(status), revision, window, thread, flags,
                               title.decode("utf-16le").split("\0", 1)[0])
        except ValueError as exc:
            raise OSError("invalid bridge reply status or title") from exc
