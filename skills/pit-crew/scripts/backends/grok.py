"""Grok Build (xAI / Cursor). Tested with 2.0.25 on Windows."""

import json
import os
import subprocess
import sys
from pathlib import Path

NAME = "grok"
DEFAULT_MODEL = "grok-4.7"
EFFORTS = ("low", "medium", "high")
DEFAULT_EFFORT = "high"
CONFIG_DIR = ".grok"
BINARY = Path.home() / ".grok" / "bin" / ("grok.exe" if os.name == "nt" else "grok")
TOOLS = "read_file,search_replace,write,grep,list_dir,glob,todo_write"

# Tool and argument names the guard uses. An unlisted tool is denied.
GUARD = {
    "read": ["read_file", "read", "list_dir", "list", "grep", "glob"],
    "write": ["search_replace", "strreplace", "write", "hashline_edit"],
    "harmless": ["todo_write", "todowrite"],
    "need_path": ["read_file", "read", "search_replace", "strreplace", "write", "hashline_edit"],
    "glob_tools": ["glob"],
    "path_keys": [
        "path", "file_path", "target_file", "target_directory", "directory", "dir_path",
        "target_notebook", "cwd",
    ],
    "pattern_keys": ["glob_pattern", "glob", "include"],
}

# Research runs: the web and nothing else. There are no project files to read.
WEB_TOOLS = "web_search,web_fetch"
WEB_GUARD = {
    "read": [], "write": [], "need_path": [], "glob_tools": [], "path_keys": [],
    "pattern_keys": [], "harmless": ["todo_write", "todowrite"],
    "web": ["web_search", "web_fetch"], "need_url": ["web_fetch"],
}


def available():
    return BINARY.exists()


def env():
    values = dict(os.environ)
    for vendor in ("CLAUDE", "CURSOR", "CODEX"):
        for part in ("MCPS", "SKILLS", "HOOKS", "RULES", "AGENTS"):
            values[f"GROK_{vendor}_{part}_ENABLED"] = "0"
    values.update(GROK_MEMORY="0", DISABLE_TELEMETRY="1", GROK_TELEMETRY_TRACE_UPLOAD="0")
    return values


def _run(args, cwd=None, timeout=60):
    return subprocess.run(
        [str(BINARY), *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8",
        errors="replace", timeout=timeout, env=env(),
    )


def _json(*args):
    out = _run(args)
    if out.returncode:
        raise RuntimeError(out.stderr.strip() or out.stdout.strip())
    return json.loads(out.stdout)


def version():
    return _run(["--version"]).stdout.strip()


def usage():
    data = _json("usage", "--json")
    extra = data.get("payAsYouGo") or {}
    return {
        "percent": float(data["usedPercent"]),
        "resets": data.get("resetsAt"),
        "extra_cents": extra.get("usedCents", 0),
        "extra_limit_cents": extra.get("limitCents", 0),
    }


def install_guard(box, state_path, guard_script):
    hooks = Path(box) / CONFIG_DIR / "hooks"
    hooks.mkdir(parents=True)
    (hooks / "guard.json").write_text(json.dumps({"hooks": {"PreToolUse": [{"hooks": [{
        "type": "command",
        "command": sys.executable,
        "args": ["-I", str(guard_script), str(state_path)],
        "failClosed": True,
        "timeout": 30,
    }]}]}}), encoding="utf-8")


def _guard_loaded(box):
    """Grok silently skips project hooks in folders it does not trust, so ask it."""
    try:
        seen = json.loads(_run(["inspect", "--json"], cwd=box).stdout)
    except ValueError:
        return False
    wanted = os.path.normcase(str(Path(box) / CONFIG_DIR / "hooks"))
    return bool(seen.get("projectTrusted")) and any(
        hook.get("event") == "pre_tool_use"
        and os.path.normcase(str(hook.get("source", {}).get("path", ""))) == wanted
        for hook in seen.get("hooks", [])
    )


def ensure_guard(box):
    """Call while the box holds no project files. True once the guard will run."""
    if _guard_loaded(box):
        return True
    # First use on this PC: trust the empty box, then check again.
    _run(
        ["-p", "Reply with: ok", "--cwd", str(box), "--trust", "-m", DEFAULT_MODEL,
         "--permission-mode", "dontAsk", "--max-turns", "1", "--no-subagents",
         "--disable-web-search", "--no-memory"],
        timeout=180,
    )
    return _guard_loaded(box)


def command(box, brief_path, model, effort, max_turns, rules, web=False):
    if web:
        access = [
            "--tools", WEB_TOOLS, "--allow", "WebSearch", "--allow", "WebFetch",
            "--deny", "Read", "--deny", "Edit",
        ]
    else:
        access = ["--tools", TOOLS, "--allow", "Edit(./**)", "--disable-web-search"]
    return [
        str(BINARY), "--prompt-file", str(brief_path), "--cwd", str(box), "--trust",
        "-m", model, "--reasoning-effort", effort, *access,
        "--permission-mode", "dontAsk", "--deny", "Bash", "--deny", "MCPTool",
        "--no-subagents", "--no-memory",
        "--max-turns", str(max_turns), "--rules", rules,
        "--output-format", "streaming-messages-json",
    ]


def parse(stream_text):
    result = {
        "tools_offered": [], "mcp": [], "calls": [], "answer": "", "finished": False,
        "is_error": False, "subtype": "no result", "session": None,
    }
    for line in stream_text.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        kind = event.get("type")
        if kind == "system" and event.get("subtype") == "init":
            result["tools_offered"] = event.get("tools", [])
            result["mcp"] = event.get("mcp_servers", [])
        elif kind == "assistant":
            for block in event.get("message", {}).get("content", []):
                if isinstance(block, dict) and block.get("type") == "tool_use":
                    result["calls"].append({"id": block.get("id"), "name": block.get("name")})
        elif kind == "result":
            result.update(
                finished=True,
                answer=str(event.get("result", "")),
                is_error=bool(event.get("is_error", False)),
                subtype=event.get("subtype", "no result"),
                session=event.get("session_id"),
            )
    return result


def tokens(session):
    try:
        return int(_json("usage", session)["session"]["totalTokens"])
    except (RuntimeError, ValueError, KeyError, TypeError):
        return None
