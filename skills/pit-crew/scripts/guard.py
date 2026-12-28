"""Pre-tool hook: allow only file tools, only inside the box.

Run as: python -I guard.py <state.json>

state.json, written by the runner from the backend's tool tables:
  box            folder the model is confined to
  change         relative paths it may write
  log            file that gets one JSON line per tool call
  hidden         folder names that are off limits (".git" and the CLI's own config)
  read, write    tool names (lower case) that read or write files
  harmless       tool names that touch nothing
  need_path      tools that must name a path
  glob_tools     tools whose "pattern" argument is a file pattern
  path_keys      argument names that hold a path
  pattern_keys   argument names that hold a file pattern
  web            web tools, allowed only in research runs (no project files there)

This file imports nothing from the project, so it works under `python -I`.
Anything it cannot understand is denied.
"""

import ipaddress
import json
import os
import socket
import sys
from urllib.parse import urlsplit


def norm(path, box):
    if not os.path.isabs(path):
        path = os.path.join(box, path)
    return os.path.normcase(os.path.realpath(path))


def inside(path, box):
    return path == box or path.startswith(box + os.sep)


def escapes(pattern):
    return ".." in pattern or os.path.isabs(pattern) or pattern.startswith("~")


def public_url(url):
    """http(s) to a host on the public internet, never this PC or the local network."""
    parts = urlsplit(url)
    host = (parts.hostname or "").rstrip(".").lower()
    if parts.scheme not in ("http", "https") or not host:
        return False
    try:
        return ipaddress.ip_address(host).is_global
    except ValueError:
        pass
    labels = host.split(".")
    if len(labels) < 2 or not labels[-1].isalpha() or labels[-1] in ("local", "localhost"):
        return False
    try:
        found = socket.getaddrinfo(host, None)
        return all(ipaddress.ip_address(item[4][0].split("%")[0]).is_global for item in found)
    except (OSError, ValueError):
        return False


def decide(event, state):
    box = os.path.normcase(os.path.realpath(state["box"]))
    tool = str(event.get("toolName") or event.get("tool_name") or "").lower()
    args = event.get("toolInput", event.get("tool_input"))
    if tool in state["harmless"]:
        return True, ""
    if tool in state.get("web", []):
        url = args.get("url") if isinstance(args, dict) else None
        if tool in state.get("need_url", []) and not url:
            return False, "no address to fetch"
        if url and not public_url(str(url)):
            return False, f"'{url}' is not a public web address"
        return True, ""
    if tool not in state["read"] and tool not in state["write"]:
        return False, f"tool '{tool}' is not allowed"
    if not isinstance(args, dict):
        return False, "arguments could not be read"

    keys = list(state["pattern_keys"])
    if tool in state["glob_tools"]:
        keys.append("pattern")
    if any(escapes(str(args.get(key) or "")) for key in keys):
        return False, "search patterns must stay inside the project folder"

    paths = [str(args[key]) for key in state["path_keys"] if args.get(key)]
    if event.get("resolvedPath"):
        paths.append(str(event["resolvedPath"]))
    if tool in state["need_path"] and not paths:
        return False, "no target path"

    allowed = {p.replace("\\", "/").lower() for p in state["change"]}
    hidden = {name.lower() for name in state["hidden"]}
    for raw in paths:
        if raw.startswith("~") or "://" in raw:
            return False, f"path '{raw}' is outside the project folder"
        full = norm(raw, box)
        if not inside(full, box):
            return False, f"path '{raw}' is outside the project folder"
        rel = os.path.relpath(full, box).replace("\\", "/").lower()
        if hidden.intersection(rel.split("/")):
            return False, f"path '{raw}' is off limits"
        if tool in state["write"] and rel not in allowed:
            return False, f"'{rel}' is not in the list of files you may change"
    return True, ""


def main():
    with open(sys.argv[1], encoding="utf-8") as handle:
        state = json.load(handle)
    event = json.loads(sys.stdin.readline() or sys.stdin.read())
    ok, reason = decide(event, state)
    record = {
        "id": event.get("toolUseId") or event.get("tool_use_id"),
        "tool": event.get("toolName") or event.get("tool_name"),
        "allowed": ok,
        "reason": reason,
    }
    with open(state["log"], "a", encoding="utf-8") as handle:
        handle.write(json.dumps(record) + "\n")
    if ok:
        print(json.dumps({"decision": "allow"}))
    else:
        print(json.dumps({"decision": "deny", "reason": "Blocked by pit-crew guard: " + reason}))


if __name__ == "__main__":
    try:
        main()
    except Exception as error:  # fail closed
        print(f"pit-crew guard failed: {error}", file=sys.stderr)
        sys.exit(2)
