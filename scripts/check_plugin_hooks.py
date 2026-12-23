#!/usr/bin/env python3
"""Verify the local orchestration release through Codex's real hook dispatcher."""

from __future__ import annotations

import argparse
import json
import os
import queue
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import build_plugin
import install

NAME = "halkliff-orchestration"
MARKET = "halkliff-local"
PLUGIN_ID = f"{NAME}@{MARKET}"
EVENTS = {"preToolUse", "subagentStart", "subagentStop", "sessionStart"}


class CheckError(Exception):
    pass


class TrustRequired(CheckError):
    pass


def require(ok, message):
    if not ok:
        raise CheckError(message)


def command(*args, cwd, env):
    result = subprocess.run(args, cwd=cwd, env=env, capture_output=True, timeout=45)
    if result.returncode:
        raise CheckError(result.stderr.decode("utf-8", "replace").strip()[:500] or "Command failed")
    return json.loads(result.stdout)


def release(root):
    manifest = json.loads((root / ".agents/plugins/marketplace.json").read_bytes())
    entries = [p for p in manifest["plugins"] if p["name"] == NAME]
    require(manifest["name"] == MARKET and len(entries) == 1, "Expected one local orchestration entry")
    source = entries[0]["source"]
    version = json.loads((root / "plugin/plugin.json").read_bytes())["version"]
    relative = f"work/plugin-package/{NAME}-{version}"
    require(source == {"source": "local", "path": f"./{relative}"}, "Update the marketplace path for this version")
    directory = build_plugin._path(root, relative, "marketplace package")
    require(directory.is_dir(), f"Build the package first: python scripts/build_plugin.py --dest {relative}")
    actual, _ = build_plugin._tree(directory)
    # A later documentation commit can advance HEAD without changing the package.
    info = json.loads(actual[build_plugin.BUILD_INFO])
    files, pins, _ = build_plugin._load_payload(root)
    expected, fingerprint = build_plugin._package_payload(files, info["source_revision"], pins)
    require(actual == expected, "Marketplace build differs from current sources or pins. Build a fresh version.")
    return version, fingerprint, expected


def installed_root(listing, expected):
    require(not listing["warnings"] and not listing["errors"],
            f"Codex hook discovery failed: {listing['warnings'] + listing['errors']}")
    hooks = [h for h in listing["hooks"] if h.get("pluginId") == PLUGIN_ID]
    require(len(hooks) == 4 and {h["eventName"] for h in hooks} == EVENTS,
            f"Expected exactly four hooks from {PLUGIN_ID}. Check the plugin installation.")
    source = Path(hooks[0]["sourcePath"])
    package = source.parents[1]
    require(source.is_absolute() and source == package / "hooks/hooks.json"
            and all(Path(h["sourcePath"]) == source and h["enabled"] for h in hooks),
            "All four hooks must be enabled and come from one installed package")
    install._check_no_links(package)
    require(build_plugin._tree(package)[0] == expected,
            "Installed package differs from the local build. Install the reviewed update first.")
    if any(h["trustStatus"] != "trusted" for h in hooks):
        raise TrustRequired("Review the four hooks in Settings > Hooks or /hooks, then rerun "
                            "python scripts/check_plugin_hooks.py without --install.")
    return package


class Responses(BaseHTTPRequestHandler):
    """Script model replies only. Codex dispatches the tools and generates every hook event."""

    timeout = 5

    def log_message(self, *args):
        pass

    def do_GET(self):
        self.reply("application/json", b'{"models":[],"data":[]}')

    def reply(self, content_type, body):
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        if self.path != "/v1/responses" or not 0 < length <= 8_000_000:
            self.send_error(400)
            return
        items = json.loads(self.rfile.read(length))["input"]
        model = self.server
        for item in items:
            if item.get("type") == "function_call_output":
                model.results[item["call_id"]] = item["output"]
        if model.recovery is not None and model.delivered is None:
            model.delivered = any(
                model.recovery in part.get("text", "")
                for item in items if item.get("role") == "developer"
                for part in item.get("content", [])
            )
        model.requests += 1
        rid = f"resp_{model.requests}"
        case, model.pending = model.pending, None
        if case:
            args = dict(message="Return OK without tools.", task_name="check", fork_turns="none")
            if case == "valid":
                args.update(model="gpt-6-luna", reasoning_effort="xhigh")
            elif case in ("stale", "selected"):
                name = "ow_2_worker_test_check" if case == "stale" else "ow_1_worker_test_check"
                args.update(task_name=name, model="gpt-6.2-sol", reasoning_effort="low")
            item = dict(type="function_call", namespace="collaboration", name="spawn_agent",
                        call_id=case, id=f"fc_{case}", arguments=json.dumps(args))
            initial = dict(item, arguments="")
        else:
            item = dict(type="message", id=f"msg_{rid}", role="assistant", status="completed",
                        content=[dict(type="output_text", text="OK", annotations=[])])
            initial = dict(item, content=[])
        events = [
            dict(type="response.created", response=dict(id=rid, status="in_progress")),
            dict(type="response.output_item.added", output_index=0, item=initial),
            dict(type="response.output_item.done", output_index=0, item=item),
            dict(type="response.completed", response=dict(id=rid, status="completed", output=[item])),
        ]
        body = "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events)
        self.reply("text/event-stream", body.encode())


@contextmanager
def local_model():
    with HTTPServer(("127.0.0.1", 0), Responses) as server:
        server.results = {}
        server.requests = 0
        server.pending = server.recovery = server.delivered = None
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            yield server
        finally:
            server.shutdown()


class Host:
    def __init__(self, process):
        self.process = process
        self.inbox = queue.Queue()
        self.events = []
        self.source = None
        self.started = {}
        self.completed = {}
        self.seq = 0
        threading.Thread(target=self.read, daemon=True).start()

    def read(self):
        try:
            for line in self.process.stdout:
                self.inbox.put(json.loads(line))
        finally:
            self.inbox.put(None)

    def wait(self, condition, label):
        deadline = time.monotonic() + 45
        while True:
            try:
                msg = self.inbox.get(timeout=max(0, deadline - time.monotonic()))
            except queue.Empty:
                raise CheckError(f"Timed out waiting for {label}") from None
            require(msg is not None, f"Codex exited while waiting for {label}")
            method = msg.get("method")
            params = msg.get("params", {})
            # Notifications can arrive before the reply to the initiating RPC.
            if method == "turn/started":
                self.started[params["threadId"]] = params["turn"]["id"]
            elif method == "turn/completed":
                self.completed[params["threadId"], params["turn"]["id"]] = params["turn"]["status"]
            elif method == "hook/completed":
                run = params["run"]
                if run.get("sourcePath") and Path(run["sourcePath"]) == self.source:
                    self.events.append(run)
            if method == "error" or "error" in msg:
                raise CheckError(f"Codex returned an error during {label}: {msg.get('error', msg.get('params'))!s}"[:500])
            if condition(msg):
                return msg
            require(time.monotonic() < deadline, f"Timed out waiting for {label}")

    def rpc(self, method, **params):
        self.seq += 1
        self.process.stdin.write(json.dumps(dict(id=self.seq, method=method, params=params)) + "\n")
        self.process.stdin.flush()
        return self.wait(lambda msg: msg.get("id") == self.seq, method)["result"]

    def turn(self, sid, *, compact=False):
        if compact:
            # The compact RPC returns no turn ID.
            self.started.pop(sid, None)
            self.rpc("thread/compact/start", threadId=sid)
            if sid not in self.started:
                self.wait(lambda _: sid in self.started, "compaction start")
            turn_id = self.started[sid]
        else:
            result = self.rpc("turn/start", threadId=sid, input=[dict(type="text", text="Local hook check.")])
            turn_id = result["turn"]["id"]
        key = sid, turn_id
        if key not in self.completed:
            self.wait(lambda _: key in self.completed, "turn completion")
        require(self.completed[key] == "completed", "Codex did not finish the check turn")

    def check_events(self, *expected):
        actual = [(run["eventName"], run["status"]) for run in self.events]
        require(actual == list(expected), f"Expected {expected}, observed {actual}")
        self.events.clear()


@contextmanager
def app_server(model, cwd, env):
    url = f"http://127.0.0.1:{model.server_port}/v1"
    provider = ('model_providers.hookcheck={name="HookCheck",base_url="' + url + '",'
                'wire_api="responses",requires_openai_auth=false,request_max_retries=0,stream_max_retries=0}')
    args = ["codex", "app-server", "--stdio", "-c", provider, "-c", 'model_provider="hookcheck"',
            "-c", "features.multi_agent_v2=true", "-c", 'web_search="disabled"',
            "-c", "check_for_update_on_startup=false"]
    with subprocess.Popen(args, cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, text=True, encoding="utf-8") as process:
        try:
            host = Host(process)
            host.rpc("initialize", clientInfo=dict(name="local_hook_check", version="1.0"),
                     capabilities=dict(experimentalApi=True))
            process.stdin.write('{"method":"initialized","params":{}}\n')
            process.stdin.flush()
            yield host
        finally:
            try:
                process.stdin.close()
            finally:
                try:
                    status = process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
                    raise CheckError("Codex did not shut down after verification") from None
                require(status == 0, f"Codex exited with status {status}")


def exercise(host, model, sid, cli, selected):
    invalid, valid = ("stale", "selected") if selected else ("invalid", "valid")
    expected = "stale policy revision" if selected else "model and reasoning_effort"
    name = "ow_1_worker_test_check" if selected else "check"
    model.pending = invalid
    host.turn(sid)
    host.check_events(("preToolUse", "blocked"))
    denial = model.results.get(invalid, "")
    require("Tool call blocked by PreToolUse hook" in denial and expected in denial,
            f"Codex did not return the expected denial for {invalid}")
    state = cli("status")
    require(state["observed_events"] == {"PreToolUse": 1} and state["guard_denials"] == 1,
            "The invalid dispatch did not produce exactly one denial and no worker")
    print(f"PASS  Blocked before worker startup ({expected}).")

    model.pending = valid
    host.turn(sid)
    require(json.loads(model.results.get(valid, "{}")).get("task_name") == f"/root/{name}",
            "Codex did not return the requested worker")
    if not any(e["eventName"] == "subagentStop" for e in host.events):
        host.wait(lambda _: any(e["eventName"] == "subagentStop" for e in host.events), "worker stop")
    host.check_events(("preToolUse", "completed"), ("subagentStart", "completed"), ("subagentStop", "completed"))
    state = cli("status")
    require(state["observed_events"] == {"PreToolUse": 2, "SubagentStart": 1, "SubagentStop": 1}
            and state["guard_denials"] == 1 and not state["observation_incomplete"],
            "Expected two dispatch checks, one denial, one worker start and one stop")
    print(f"PASS  Dispatch {name} allowed. Worker started and stopped once.")


def check_recovery(host, model, sid, run, cli):
    host.turn(sid, compact=True)
    model.recovery = f"run={run['run_id']}; coord={run['coord']}; CLI={run['cli']}; core={run['core']}"
    host.turn(sid)
    host.check_events(("sessionStart", "completed"))
    # SessionStart can lack a stable ID. Observe delivery directly instead of counting it.
    require(model.delivered, "The first model request after compaction lacked the pinned recovery context")
    state = cli("status")
    require(state["active"] and state["session_observed"] and state["run_id"] == run["run_id"]
            and state["package_fingerprint"] == run["package_fingerprint"], "Unexpected session or runtime pin")
    print("PASS  Compaction restored the run and pinned paths on the next model request.")


def verify(folder, expected, fingerprint, env):
    cwd, coord = folder / "project", folder / "coord"
    cwd.mkdir()
    coord.mkdir()
    subprocess.run(["git", "init", "--quiet"], cwd=cwd, env=env, check=True, timeout=15)
    with local_model() as model, app_server(model, cwd, env) as host:
        listing = host.rpc("hooks/list", cwds=[str(cwd)])["data"][0]
        package = installed_root(listing, expected)
        host.source = package / "hooks/hooks.json"
        print("PASS  Installed files match. All four hooks enabled and trusted.")
        thread = host.rpc("thread/start", cwd=str(cwd), ephemeral=True, sandbox="read-only",
                          approvalPolicy="never", model="gpt-6-luna", modelProvider="hookcheck",
                          baseInstructions="Local verification only. No external actions.")
        require(thread["modelProvider"] == "hookcheck", "Unexpected model provider")
        sid = thread["thread"]["id"]
        listing = host.rpc("hooks/list", threadId=sid)["data"][0]
        require(installed_root(listing, expected) == package, "Thread resolved a different installation")

        def cli(action, *args):
            return command(sys.executable, "-B", str(package / "scripts/orchestration.py"), action,
                           "--session", sid, *args, cwd=cwd, env=env)

        policy = folder / "policy.json"
        policy.write_text(json.dumps({
            "schema_version": 1, "revision": 1, "resources": {}, "adapters": {},
            "roles": {"worker": {"model": "gpt-6.2-sol", "effort": "low"}},
            "grants": {"test": {"owner": sid, "roles": ["worker"], "adapters": [],
                                "resources": [], "workspace": str(cwd), "basis_ref": "local hook check"}},
        }), encoding="utf-8")
        for mode in ("legacy", "selected"):
            options = ["--policy", str(policy)] if mode == "selected" else []
            run = cli("activate", "--author-repo", str(cwd), "--coord-root", str(coord),
                      "--plugin-data", str(folder / mode), *options)
            try:
                require(run["session_id"] == sid and run["package_fingerprint"] == fingerprint,
                        "Activated a different session or package")
                exercise(host, model, sid, cli, mode == "selected")
                if mode == "selected":
                    check_recovery(host, model, sid, dict(run, coord=str(coord)), cli)
            finally:
                require(cli("deactivate")["deactivated"] == 1, "Could not deactivate the check session")


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--install", action="store_true",
                        help="install this checkout's already built local package before verification")
    args = parser.parse_args()
    root = build_plugin._repo_root()
    with tempfile.TemporaryDirectory(prefix="hooks-") as tmp:
        folder = Path(tmp)
        env = dict(os.environ, ORCHESTRATE_WORK_LOCATOR=str(folder / "locator.json"))
        for key in ("CODEX_THREAD_ID", "PLUGIN_ROOT", "PLUGIN_DATA", "GIT_DIR", "GIT_WORK_TREE",
                    "GIT_COMMON_DIR", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY"):
            env.pop(key, None)
        version, fingerprint, expected = release(root)
        print(f"Checking {NAME} {version} ({fingerprint})", flush=True)
        if args.install:
            markets = command("codex", "plugin", "marketplace", "list", "--json", cwd=root, env=env)
            roots = [Path(m["root"]) for m in markets["marketplaces"] if m["name"] == MARKET]
            require(roots == [root], f"Register this checkout as {MARKET} before installing")
            command("codex", "plugin", "add", PLUGIN_ID, "--json", cwd=root, env=env)
        verify(folder, expected, fingerprint, env)
    print("PASS  Live Codex hook checks completed with local model replies. Test session removed.")


if __name__ == "__main__":
    try:
        main()
    except TrustRequired as exc:
        print(f"PENDING  {exc}", file=sys.stderr)
        sys.exit(2)
    except (CheckError, build_plugin.BuildError, install.InstallError, OSError, subprocess.SubprocessError,
            ValueError, KeyError, TypeError, IndexError) as exc:
        print(f"FAILED  {exc}", file=sys.stderr)
        sys.exit(1)
