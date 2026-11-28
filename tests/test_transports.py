from contextlib import contextmanager
import http.client
import json
import os
from pathlib import Path
from queue import Queue
import socket
import subprocess
import sys
import tempfile
from threading import Thread
import time
from uuid import uuid4

import anyio
import pytest
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

PROJECT = Path(__file__).resolve().parents[1]
ENV = {**os.environ, "PYTHONPATH": str(PROJECT / "src"), "PYTHONUTF8": "1"}

INIT = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {"protocolVersion": "2025-11-25", "capabilities": {},
                   "clientInfo": {"name": "wave1-test", "version": "1"}}}
INITIALIZED = {"jsonrpc": "2.0", "method": "notifications/initialized"}


@contextmanager
def subprocess_program(argv):
    with tempfile.TemporaryFile() as error:
        process = subprocess.Popen([sys.executable, *argv], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=error, cwd=PROJECT, env=ENV)
        try:
            yield process, error
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=8)
            process.stdin.close()
            process.stdout.close()


def send(process, payload):
    process.stdin.write(json.dumps(payload, ensure_ascii=False).encode() + b"\n")
    process.stdin.flush()


def read_line(process, timeout=20) -> bytes:
    output = Queue()
    Thread(target=lambda: output.put(process.stdout.readline()), daemon=True).start()
    return output.get(timeout=timeout)


NATIVE_NODES = [
    {"id": "header", "op": "native.header@1", "inputs": {"file_ref": "work://copy/02_块体模型.blk"}},
    {"id": "bridge", "op": "bridge.inspect@1"},
    {"id": "python", "op": "py27.probe@1"},
    {"id": "desktop", "op": "ui.observe@1"},
]
NATIVE_SCOPES = [node["op"] for node in NATIVE_NODES]


def native_plan(handle):
    return {"schema": "3dmine-plan/v2", "operation_id": "Native-" + uuid4().hex,
            "capability_token": handle["token"], "expected_generation": handle["generation"], "nodes": NATIVE_NODES}


def check_native_result(result):
    assert result["status"] == "ok", result
    outputs = result["data"]["outputs"]
    assert outputs["header"]["header"]["format"] == "3DMine_Block_Model_2.0"
    assert outputs["bridge"]["ui_state"]["session_id"] == outputs["desktop"]["ui_state"]["session_id"]
    assert len(outputs["python"]["runtime"]["classes"]) == 98
    assert outputs["desktop"]["tree"]["desktop"].startswith("Dmine-")


@pytest.mark.parametrize("native", [False, True])
def test_stdio_raw_fd1_purity_and_structured_content(native):
    injection = """
import os
from dmine_agent import mcp_server
original = mcp_server._service
def injected(args):
    print("wave1-test-python-print", flush=True)
    os.write(1, b"wave1-test-fd-1\\n")
    return original(args)
mcp_server._service = injected
raise SystemExit(mcp_server.main())
"""
    with subprocess_program(["-c", injection, *(["--native"] if native else [])]) as (process, stderr):
        send(process, INIT)
        assert json.loads(read_line(process, timeout=75 if native else 20))["result"]["serverInfo"]["name"] == "3dmine-agent"
        send(process, INITIALIZED)
        send(process, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        raw = read_line(process)
        response = json.loads(raw)
        assert len(response["result"]["tools"]) == 22
        assert len(raw.rstrip(b"\r\n")) < 22000
        print(f"stdio tools/list full UTF-8 JSON-RPC bytes={len(raw.rstrip())}")
        send(process, {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                       "params": {"name": "dmine_status", "arguments": {}}})
        tier = "L3_UI_AUTOMATION" if native else "L0_HEADLESS"
        assert json.loads(read_line(process))["result"]["structuredContent"]["data"]["tier"] == tier
        send(process, {"jsonrpc": "2.0", "id": 4, "method": "tools/call",
                       "params": {"name": "dmine_discover", "arguments": {} }})
        invalid = json.loads(read_line(process))["result"]
        assert invalid["isError"] is True and invalid["structuredContent"]["status"] == "error"
        if native:
            def call(number, name, arguments):
                send(process, {"jsonrpc": "2.0", "id": number, "method": "tools/call",
                               "params": {"name": name, "arguments": arguments}})
                result = json.loads(read_line(process))["result"]
                assert not result["isError"], result
                return result["structuredContent"]

            handle = call(5, "dmine_capability", {"scopes": NATIVE_SCOPES})["data"]
            plan = native_plan(handle)
            assert call(6, "dmine_plan_compile", {"plan": plan})["status"] == "ok"
            check_native_result(call(7, "dmine_plan_run", {"plan": plan}))
        process.stdin.close()
        assert process.wait(timeout=15) == 0
        assert process.stdout.read() == b""
        stderr.seek(0)
        diagnostics = stderr.read()
        assert b"wave1-test-python-print" in diagnostics and b"wave1-test-fd-1" in diagnostics


def _http(port, *, host, origin=None, duplicate_origin=None, method="POST"):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        body = json.dumps(INIT).encode()
        connection.putrequest(method, "/mcp", skip_host=True)
        connection.putheader("Host", host)
        connection.putheader("Accept", "application/json, text/event-stream")
        connection.putheader("Content-Type", "application/json")
        connection.putheader("Content-Length", str(len(body)))
        if origin is not None:
            connection.putheader("Origin", origin)
        if duplicate_origin is not None:
            connection.putheader("Origin", duplicate_origin)
        connection.endheaders(body)
        response = connection.getresponse()
        return response.status, response.read()
    finally:
        connection.close()


@pytest.mark.parametrize("native", [False, True])
def test_loopback_streamable_http_real_requests(native):
    with socket.socket(socket.AF_INET) as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    with subprocess_program(["-m", "dmine_agent.mcp_server", "--transport", "streamable-http",
                             "--port", str(port), *(["--native"] if native else [])]) as (process, stderr):
        deadline = time.monotonic() + (75 if native else 15)
        while time.monotonic() < deadline:
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=.1):
                    break
            except OSError:
                if process.poll() is not None:
                    stderr.seek(0)
                    raise AssertionError(stderr.read().decode(errors="replace"))
                time.sleep(.1)
        else:
            raise AssertionError("loopback MCP server did not start")
        own = f"127.0.0.1:{port}"
        origin = f"http://{own}"
        success, initialized = _http(port, host=own, origin=origin)
        assert success == 200 and json.loads(initialized)["result"]["serverInfo"]["name"] == "3dmine-agent"
        cases = [
            _http(port, host=f"rebind.invalid:{port}")[0],
            _http(port, host=own, origin="https://cross-site.invalid")[0],
            _http(port, host=own, origin=f"http://localhost:{port}")[0],
            _http(port, host=own, origin=origin, duplicate_origin=origin)[0],
            _http(port, host=own, origin="null", method="GET")[0],
        ]
        assert cases == [403] * len(cases)
        print(f"HTTP same-origin={success}, rejected Host/Origin cases={cases}")

        async def client_check():
            async with streamable_http_client(f"{origin}/mcp") as (read, write, _):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    tools = await session.list_tools()
                    assert len(tools.tools) == 22
                    result = await session.call_tool("dmine_discover", {"query": "普通克里金"})
                    assert not result.isError and result.structuredContent["data"]["hits"][0]["key"] == "OrdinaryKriging"
                    if native:
                        handle = await session.call_tool("dmine_capability", {"scopes": NATIVE_SCOPES})
                        assert not handle.isError
                        plan = native_plan(handle.structuredContent["data"])
                        result = await session.call_tool("dmine_plan_run", {"plan": plan})
                        assert not result.isError
                        check_native_result(result.structuredContent)

        anyio.run(client_check)


def test_cli_json_and_stateful_repl():
    args = ["-m", "dmine_agent.cli", "--json"]
    direct = subprocess.run([sys.executable, *args, "call", "dmine_status"], env=ENV, cwd=PROJECT,
                            capture_output=True, check=True, timeout=15)
    assert json.loads(direct.stdout)["status"] == "ok"
    with subprocess_program([*args, "repl"]) as (process, _):
        send(process, {"tool": "dmine_capability", "arguments": {"scopes": ["native.header@1"]}})
        issued = json.loads(read_line(process))["data"]
        plan = {"schema": "3dmine-plan/v2", "operation_id": "from-repl", "capability_token": issued["token"],
                "expected_generation": issued["generation"], "nodes": [{"id": "header", "op": "native.header@1",
                    "route": "L0_HEADLESS", "inputs": {"file_ref": "work://copy/02_块体模型.blk"}}]}
        send(process, {"tool": "dmine_plan_run", "arguments": {"plan": plan}})
        result = json.loads(read_line(process))
        assert result["data"]["outputs"]["header"]["header"]["format"] == "3DMine_Block_Model_2.0"
        process.stdin.write(b"exit\n")
        process.stdin.flush()
        assert process.wait(timeout=15) == 0
