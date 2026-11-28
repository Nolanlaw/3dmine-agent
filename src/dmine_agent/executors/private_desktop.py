"""Launch owned Windows processes on a desktop without switching the input desktop."""

import ctypes as C
from ctypes import wintypes as W
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
from uuid import uuid4


class _StartupInfo(C.Structure):
    _fields_ = [
        ("cb", W.DWORD), ("reserved", W.LPWSTR), ("desktop", W.LPWSTR), ("title", W.LPWSTR),
        *((name, W.DWORD) for name in ("x", "y", "width", "height", "cols", "rows", "fill", "flags")),
        ("show", W.WORD), ("reserved2_size", W.WORD), ("reserved2", C.c_void_p),
        ("stdin", W.HANDLE), ("stdout", W.HANDLE), ("stderr", W.HANDLE),
    ]


class _ProcessInformation(C.Structure):
    _fields_ = [("process", W.HANDLE), ("thread", W.HANDLE), ("pid", W.DWORD), ("tid", W.DWORD)]


class _JobLimits(C.Structure):
    _fields_ = [("process_time", C.c_longlong), ("job_time", C.c_longlong),
                ("flags", W.DWORD), ("minimum", C.c_size_t), ("maximum", C.c_size_t),
                ("active", W.DWORD), ("affinity", C.c_size_t), ("priority", W.DWORD),
                ("scheduling", W.DWORD)]


class _JobInformation(C.Structure):
    _fields_ = [("limits", _JobLimits), ("io", C.c_ulonglong * 6),
                ("process_memory", C.c_size_t), ("job_memory", C.c_size_t),
                ("peak_process", C.c_size_t), ("peak_job", C.c_size_t)]


def _api(dll, name, result, *arguments):
    function = getattr(dll, name)
    function.restype, function.argtypes = result, arguments
    return function


class PrivateDesktop:
    def __init__(self):
        if os.name != "nt":
            raise OSError("private desktops require Windows")
        user = C.WinDLL("user32", use_last_error=True)
        kernel = C.WinDLL("kernel32", use_last_error=True)
        self._name = "Dmine-" + uuid4().hex
        self._processes = {}
        self._object_info = _api(user, "GetUserObjectInformationW", W.BOOL,
                                 W.HANDLE, C.c_int, W.LPVOID, W.DWORD, C.POINTER(W.DWORD))
        self._close_desktop = _api(user, "CloseDesktop", W.BOOL, W.HANDLE)
        self._input_desktop = _api(user, "OpenInputDesktop", W.HANDLE, W.DWORD, W.BOOL, W.DWORD)
        self._thread_desktop = _api(user, "GetThreadDesktop", W.HANDLE, W.DWORD)
        self._set_desktop = _api(user, "SetThreadDesktop", W.BOOL, W.HANDLE)
        current_thread = _api(kernel, "GetCurrentThreadId", W.DWORD)
        original = self._thread_desktop(current_thread())
        station = _api(user, "GetProcessWindowStation", W.HANDLE)()
        self.name = self._object_name(station) + "\\" + self._name
        self._create_process = _api(kernel, "CreateProcessW", W.BOOL, W.LPCWSTR, W.LPWSTR,
                                   W.LPVOID, W.LPVOID, W.BOOL, W.DWORD, W.LPVOID, W.LPCWSTR,
                                   C.POINTER(_StartupInfo), C.POINTER(_ProcessInformation))
        self._close_handle = _api(kernel, "CloseHandle", W.BOOL, W.HANDLE)
        self._wait = _api(kernel, "WaitForSingleObject", W.DWORD, W.HANDLE, W.DWORD)
        self._exit_code = _api(kernel, "GetExitCodeProcess", W.BOOL, W.HANDLE, C.POINTER(W.DWORD))
        self._kill = _api(kernel, "TerminateProcess", W.BOOL, W.HANDLE, W.UINT)
        self._assign_job = _api(kernel, "AssignProcessToJobObject", W.BOOL, W.HANDLE, W.HANDLE)
        self._resume_thread = _api(kernel, "ResumeThread", W.DWORD, W.HANDLE)
        job_create = _api(kernel, "CreateJobObjectW", W.HANDLE, W.LPVOID, W.LPCWSTR)
        job_limits = _api(kernel, "SetInformationJobObject", W.BOOL, W.HANDLE, C.c_int, W.LPVOID, W.DWORD)
        self._callback = C.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
        self._enum_windows = _api(user, "EnumDesktopWindows", W.BOOL, W.HANDLE, self._callback, W.LPARAM)
        self._window_pid = _api(user, "GetWindowThreadProcessId", W.DWORD, W.HWND, C.POINTER(W.DWORD))
        self._window_title = _api(user, "GetWindowTextW", C.c_int, W.HWND, W.LPWSTR, C.c_int)
        self._window_class = _api(user, "GetClassNameW", C.c_int, W.HWND, W.LPWSTR, C.c_int)
        self._window_visible = _api(user, "IsWindowVisible", W.BOOL, W.HWND)
        create = _api(user, "CreateDesktopW", W.HANDLE, W.LPCWSTR, W.LPCWSTR,
                      W.LPVOID, W.DWORD, W.DWORD, W.LPVOID)
        # CreateWindow, CreateMenu, HookControl, ReadObjects, Enumerate and WriteObjects.
        self._desktop = create(self._name, None, None, 0, 0x00CF, None)
        if not self._desktop:
            raise C.WinError(C.get_last_error())
        if self._thread_desktop(current_thread()) != original and not self._set_desktop(original):
            error = C.WinError(C.get_last_error())
            self._close_desktop(self._desktop)
            raise error
        self._job = job_create(None, None)
        limits = _JobInformation(limits=_JobLimits(flags=0x2000))  # KILL_ON_JOB_CLOSE
        if not self._job or not job_limits(self._job, 9, C.byref(limits), C.sizeof(limits)):
            error = C.WinError(C.get_last_error())
            if self._job:
                self._close_handle(self._job)
            self._close_desktop(self._desktop)
            raise error

    def _object_name(self, handle):
        value, size = C.create_unicode_buffer(256), W.DWORD()
        if not handle or not self._object_info(handle, 2, value, C.sizeof(value), C.byref(size)):
            raise C.WinError(C.get_last_error())
        return value.value

    def input_desktop_name(self):
        desktop = self._input_desktop(0, False, 1)
        if not desktop:
            raise C.WinError(C.get_last_error())
        try:
            return self._object_name(desktop)
        finally:
            self._close_desktop(desktop)

    def launch(self, executable: Path, args=(), *, cwd: Path, env: dict[str, str]) -> int:
        if not self._desktop:
            raise RuntimeError("private desktop is closed")
        exe = str(executable.resolve(strict=True))
        argv = C.create_unicode_buffer(subprocess.list2cmdline([exe, *map(str, args)]))
        environment = C.create_unicode_buffer("\0".join(f"{k}={v}" for k, v in sorted(env.items(), key=lambda x: x[0].upper())) + "\0\0")
        startup = _StartupInfo(cb=C.sizeof(_StartupInfo), desktop=self.name)
        result = _ProcessInformation()
        if not self._create_process(exe, argv, None, None, False, 0x08000404, environment,
                                    str(cwd.resolve(strict=True)), C.byref(startup), C.byref(result)):
            raise C.WinError(C.get_last_error())
        try:
            if not self._assign_job(self._job, result.process) or self._resume_thread(result.thread) == 0xffffffff:
                raise C.WinError(C.get_last_error())
        except BaseException:
            self._kill(result.process, 1)
            self._close_handle(result.process)
            raise
        finally:
            self._close_handle(result.thread)
        self._processes[result.pid] = result.process
        return result.pid

    def windows(self, pid):
        if pid not in self._processes:
            raise ValueError("process does not belong to this desktop owner")
        windows = []

        @self._callback
        def collect(hwnd, _):
            owner = W.DWORD()
            tid = self._window_pid(hwnd, C.byref(owner))
            if owner.value == pid:
                title, kind = C.create_unicode_buffer(1024), C.create_unicode_buffer(256)
                self._window_title(hwnd, title, len(title))
                self._window_class(hwnd, kind, len(kind))
                windows.append({"hwnd": hwnd, "tid": tid, "title": title.value,
                                "class": kind.value, "visible": bool(self._window_visible(hwnd))})
            return True

        C.set_last_error(0)
        if not self._enum_windows(self._desktop, collect, 0) and C.get_last_error():
            raise C.WinError(C.get_last_error())
        return windows

    def poll(self, pid):
        handle = self._processes[pid]
        state = self._wait(handle, 0)
        if state == 258:
            return None
        code = W.DWORD()
        if state != 0 or not self._exit_code(handle, C.byref(code)):
            raise C.WinError(C.get_last_error())
        return code.value

    def viewport_input(self, pid, window, verb, x=0.5, y=0.5):
        """Send viewport-local input without affecting the host input desktop."""
        if pid not in self._processes or self.poll(pid) is not None:
            raise ValueError("viewport input requires a running private desktop process")
        if verb not in ("pick", "finish", "escape") or not (0 < x < 1 and 0 < y < 1):
            raise ValueError("unsupported private viewport input")
        with ThreadPoolExecutor(max_workers=1) as worker:
            worker.submit(self._viewport_input, pid, window, verb, x, y).result()

    def _viewport_input(self, pid, window, verb, x, y):
        user = C.WinDLL("user32", use_last_error=True)
        kernel = C.WinDLL("kernel32", use_last_error=True)
        current = _api(kernel, "GetCurrentThreadId", W.DWORD)
        previous = self._thread_desktop(current())
        if not self._set_desktop(self._desktop):
            raise C.WinError(C.get_last_error())
        try:
            owner = W.DWORD()
            kind = C.create_unicode_buffer(256)
            size = W.RECT()
            rect = _api(user, "GetClientRect", W.BOOL, W.HWND, C.POINTER(W.RECT))
            post = _api(user, "PostMessageW", W.BOOL, W.HWND, W.UINT, W.WPARAM, W.LPARAM)
            if (not self._window_pid(window, C.byref(owner)) or owner.value != pid or
                    not self._window_class(window, kind, len(kind)) or
                    not (kind.value.startswith("Afx:") and kind.value.endswith(":2b")) or
                    not rect(window, C.byref(size)) or min(size.right, size.bottom) < 2):
                raise ValueError("target is not the owned VisualMine viewport")
            point = min(size.right - 1, round(size.right * x)) | (min(size.bottom - 1, round(size.bottom * y)) << 16)
            messages = {
                "pick": ((0x0200, 0, point), (0x0201, 1, point), (0x0202, 0, point)),
                "finish": ((0x0204, 2, point), (0x0205, 0, point)),
                "escape": ((0x0100, 0x1B, 1), (0x0101, 0x1B, 0xC0000001)),
            }
            for event in messages[verb]:
                if not post(window, *event):
                    raise C.WinError(C.get_last_error())
        finally:
            if not self._set_desktop(previous):
                raise C.WinError(C.get_last_error())

    def stop(self, pid):
        handle = self._processes[pid]
        if self.poll(pid) is None and not self._kill(handle, 1):
            error = C.WinError(C.get_last_error())
            if self._wait(handle, 1000) != 0:
                raise error
        if self._wait(handle, 5000) != 0:
            raise TimeoutError(f"owned process {pid} did not stop")
        self._processes.pop(pid)
        self._close_handle(handle)

    def close(self):
        try:
            for pid in list(self._processes):
                self.stop(pid)
        finally:
            if self._job:
                self._close_handle(self._job)
                self._job = None
        if self._desktop:
            if not self._close_desktop(self._desktop):
                raise C.WinError(C.get_last_error())
            self._desktop = None

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


def runtime_environment(root: Path, python27: Path | None = None) -> dict[str, str]:
    """Preserve Windows Shell known folders and scope runtime paths to the child."""
    work = root / "work"
    paths = [str(root / "bin/nt_x64")]
    env = dict(os.environ)
    env.update(TEMP=str(work), TMP=str(work))
    if python27 is not None:
        paths.insert(0, str(python27))
        env["PYTHONHOME"] = str(python27)
        env["PYTHONPATH"] = str(root / "bin/nt_x64")
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["PYTHONNOUSERSITE"] = "1"
    env["PATH"] = os.pathsep.join([*paths, env.get("PATH", "")])
    return env
