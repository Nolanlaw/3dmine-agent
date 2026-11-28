"""Drive an owned workflow through the shared native SDK and private desktop."""

import json
import shutil
from time import monotonic, sleep
from uuid import uuid4

from ..baseline import sha256
from ..cas import atomic_write
from .native_pipe_client import Action, Status
from .ports import Route


def write(path, value):
    atomic_write(path, (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode())


class WorkflowRuntime:
    def __init__(self, workspace, raw, tag):
        from ..sdk import MineClient

        self.client = MineClient(workspace)
        self.slot = workspace._executors[Route.L1].pool._slot(workspace.name)
        self.raw, self.tag = raw, tag
        self.steps = []

    def record(self, step):
        self.steps.append(step)
        write(self.raw / f"{self.tag}-steps.json", self.steps)

    def run(self, op, inputs=None):
        plan = self.client.plan("Topic-" + uuid4().hex, [op]).add("step", op, inputs=inputs)
        result = self.client.run(plan)["outputs"]["step"]
        self.record({"operation": op, "inputs": inputs, "result": result})
        if result.get("blocked") and op != "ui.observe@1":
            raise RuntimeError(f"{op} blocked: {result}")
        return result

    def inspect(self):
        return self.run("bridge.inspect@1")["ui_state"]

    def open(self, name):
        return self.run("bridge.open@1", {"file_ref": f"work://drawing/{name}",
                                         "ui_tree_revision": self.inspect()["ui_tree_revision"]})["ui_state"]

    def command(self, key, *, modal=None):
        args = {"command": key, "ui_tree_revision": self.inspect()["ui_tree_revision"]}
        return self.run("bridge.command@1", args | ({"modal": modal} if modal else {}))

    def draft_command(self, key, *, modal=None, draft=True):
        """Dispatch one of the 37 sign-off-gated blasting CAD commands."""
        args = {"command": key, "draft_for_human_signoff": draft,
                "ui_tree_revision": self.inspect()["ui_tree_revision"]}
        return self.run("native.blasting_cad@1", args | ({"modal": modal} if modal else {}))

    def observe(self):
        for _ in range(6):
            result = self.run("ui.observe@1")
            if not result.get("blocked"):
                return result
            sleep(.15)
        raise RuntimeError(f"UI observation did not stabilize: {result}")

    def act(self, observed, verb, selector, *, parameter=None, **options):
        state = observed["ui_state"]
        action = {"verb": verb, "selector": {"root": state["window"], **selector},
                  "modal": state["modal_title"], **options}
        args = {"ui_tree_revision": state["ui_tree_revision"], "action": action}
        if parameter:
            args["parameter_ref"] = parameter
        return self.run("ui.act@1", args)

    def click(self, name, **options):
        return self.act(self.observe(), "click", {"source": "MSAA", "windowClass": "Button",
                                                 "path": "0", "name": name}, **options)

    def export(self, leaf):
        receipt = self.run("bridge.export@1", {"filename": leaf, "ui_tree_revision": self.inspect()["ui_tree_revision"]})
        saved = self.raw / leaf
        shutil.copyfile(receipt["artifact"]["path"], saved)
        if sha256(saved) != receipt["artifact"]["sha256"]:
            raise ValueError("archive copy differs from the native export")
        return saved

    def fit(self):
        self.run("bridge.fit_world@1", {"ui_tree_revision": self.inspect()["ui_tree_revision"]})

    def capture(self, leaf):
        result = self.run("bridge.capture@1", {"ui_tree_revision": self.inspect()["ui_tree_revision"]})
        path = self.raw / leaf
        shutil.copyfile(result["artifact"]["path"], path)
        return path

    def viewport(self):
        snapshot = self.observe()
        window = snapshot["ui_state"]["window"]
        matches = [r["hwnd"] for r in snapshot["tree"]["rows"] if r["source"] == "MSAA" and r["path"] == "0"
                   and r["root"] == window and r["nativeWindow"]
                   and r["windowClass"].startswith("Afx:") and r["windowClass"].endswith(":2b")]
        if len(matches) != 1 or snapshot["ui_state"]["modal_title"] is not None:
            raise ValueError("native workflow needs one observed VisualMine viewport")
        return matches[0]

    def invoke(self, action, argument=""):
        return self.slot.pipe.call(action, self.slot.pipe.call(Action.INSPECT).revision, argument)

    def viewport_input(self, view, verb, x=.5, y=.5):
        if self.invoke(Action.INSPECT).modal:
            raise RuntimeError("a native modal owns input")
        self.slot.desktop.viewport_input(self.slot.pid, view, verb, x, y)
        self.record({"viewport": view, "verb": verb, "position": [x, y]})

    def await_ready(self, view=None):
        escape = monotonic() + 2.5
        deadline = monotonic() + 15
        while monotonic() < deadline:
            status = self.invoke(Action.PROBE)
            if status.status == Status.OK:
                return
            if status.status not in (Status.BUSY, Status.STALE_UI_REVISION):
                raise RuntimeError(f"native workflow stopped before completion: {status}")
            if view is not None and monotonic() > escape:
                self.viewport_input(view, "escape")
                view = None
            sleep(.1)
        raise TimeoutError("native workflow did not become ready")

    def geometry(self, label):
        leaf = f"{self.tag}-{label}.json"
        path = self.slot.work / leaf
        if path.exists():
            raise FileExistsError(path)
        reply = self.invoke(Action.TOPIC_GEOMETRY, leaf)
        if reply.status != Status.OK or not path.is_file():
            raise RuntimeError(f"native topic geometry did not return a file: {reply}")
        result = self.raw / leaf
        shutil.copyfile(path, result)
        return json.loads(result.read_bytes())
