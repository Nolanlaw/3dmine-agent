"""Run fixed 3DMine Python 2.7 procedures in an owned subprocess."""

import json
import math
from pathlib import Path
import subprocess

from ..baseline import PROJECT, is_link
from .ports import Dispatch, Route
from .private_desktop import runtime_environment


_PROCEDURE = r"""
import json
import os
import sys
import types
import mine
import mine_enum

def module_path(module):
    path = os.path.realpath(module.__file__)
    return path if isinstance(path, unicode) else path.decode(sys.getfilesystemencoding())

request = json.load(sys.stdin)
if request['operation'] == 'probe':
    result = {
        'python': list(sys.version_info[:3]),
        'mine_origin': module_path(mine),
        'enum_origin': module_path(mine_enum),
        'classes': sorted(n for n, v in vars(mine).items() if isinstance(v, type) and not n.startswith('_')),
        'enums': sorted(n for n, v in vars(mine_enum).items() if isinstance(v, (type, types.ClassType))
                        and getattr(v, '__module__', None) == 'mine_enum' and not n.startswith('_')),
    }
elif request['operation'] == 'point3d':
    point = mine.Point3d(*request['xyz'])
    result = {'xyz': [point.x, point.y, point.z]}
else:
    raise ValueError('procedure is not registered')
sys.stdout.write(json.dumps(result) + '\n')
"""


class Py27SandboxError(RuntimeError):
    pass


class Py27Sandbox:
    route = Route.L2

    def __init__(self, shadow: Path, *, timeout=10):
        cache = PROJECT / ".shadow-runtime"
        self.shadow = shadow.resolve(strict=True)
        if self.shadow.parent != cache or is_link(shadow):
            raise ValueError("expected a physical shadow instance")
        self.python_home = cache / "py27"
        self.binary = self.shadow / "bin/nt_x64"
        self.work = self.shadow / "work"
        self.python = self.python_home / "python.exe"
        for path in (self.python_home, self.python, self.shadow / "bin", self.binary, self.work,
                     self.binary / "mine.pyd", self.binary / "mine_enum.py"):
            if is_link(path):
                raise ValueError("sandbox paths must not traverse reparse points")
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("positive, finite sandbox timeout required")
        self.timeout = timeout

    def _run(self, request):
        # -c adds the current directory ahead of PYTHONPATH. Use the protected
        # binary directory as cwd, with scratch paths supplied in the environment.
        try:
            result = subprocess.run([str(self.python), "-B", "-s", "-S", "-c", _PROCEDURE],
                                    cwd=self.binary, env=runtime_environment(self.shadow, self.python_home),
                                    input=json.dumps(request, allow_nan=False).encode("ascii"),
                                    capture_output=True, timeout=self.timeout, creationflags=subprocess.CREATE_NO_WINDOW)
        except subprocess.TimeoutExpired as exc:
            raise Py27SandboxError("Py2.7 procedure timed out and its child was terminated") from exc
        if result.returncode != 0:
            raise Py27SandboxError(f"Py2.7 child exited with {result.returncode:#x}")
        try:
            document = json.loads(result.stdout)
        except (UnicodeError, ValueError) as exc:
            raise Py27SandboxError("Py2.7 procedure did not return a JSON object") from exc
        if not isinstance(document, dict):
            raise Py27SandboxError("unexpected Py2.7 procedure response")
        return document

    def probe(self):
        result = self._run({"operation": "probe"})
        if (result.get("python") != [2, 7, 18] or
                Path(result.get("mine_origin", "")).resolve() != self.binary / "mine.pyd" or
                Path(result.get("enum_origin", "")).resolve() not in {self.binary / "mine_enum.py",
                                                                      self.binary / "mine_enum.pyc"} or
                not all(isinstance(result.get(key), list) and all(isinstance(n, str) for n in result[key])
                        for key in ("classes", "enums"))):
            raise Py27SandboxError("unexpected vendor module or interpreter provenance")
        return result

    def point3d(self, x, y, z):
        xyz = (x, y, z)
        if any(type(v) not in {int, float} or abs(v) > 1e12 or not math.isfinite(v) for v in xyz):
            raise ValueError("Point3d coordinates must be finite numbers within 1e12")
        result = self._run({"operation": "point3d", "xyz": xyz})
        if result.get("xyz") != list(xyz):
            raise Py27SandboxError("Point3d did not round-trip coordinates")
        return result

    def execute(self, request: Dispatch):
        if request.route != self.route:
            raise PermissionError("Py2.7 executor received a different route")
        if request.operation == "py27.probe@1" and not request.inputs:
            return {"runtime": self.probe()}
        if request.operation == "py27.point3d@1" and set(request.inputs) == {"x", "y", "z"}:
            return {"point": self.point3d(**request.inputs)}
        raise ValueError("unregistered Py2.7 operation")
