# Adding another CLI

A CLI joins the crew only if its model can be confined. Check this before writing code:

1. It runs headless from a prompt file and emits machine-readable events, including each tool call
   with an id, and whether the run ended in an error.
2. It has a hook (or equivalent) that sees every tool call before it runs, can deny it, and can be
   made to deny when the hook itself fails. Permission patterns alone are not enough.
3. Its shell, web, subagent and MCP tools can be removed or are denied by the hook.
4. Its provider's terms for your code are acceptable. Free tiers often train on it.

If any of these fails, do not add it.

## The module

Add `scripts/backends/<name>.py` and register it in `backends/__init__.py`. `grok.py` is the model.

| Member | Meaning |
|---|---|
| `NAME`, `DEFAULT_MODEL`, `EFFORTS`, `CONFIG_DIR` | `CONFIG_DIR` is the CLI's folder in the box, hidden from the model |
| `available()`, `version()` | Installed, and which version (a new version needs a new self-test) |
| `usage()` | `percent`, `resets`, `extra_cents`, `extra_limit_cents`, or `None` |
| `GUARD` | Tool and argument names, see `guard.py` |
| `install_guard(box, state_path, guard_script)` | Write the CLI's hook configuration |
| `ensure_guard(box)` | `True` only when the CLI confirms the hook will run |
| `command(box, brief_path, model, effort, max_turns, rules)` | Command line |
| `env()` | Environment with imports of other tools' configuration and telemetry off |
| `parse(text)` | `tools_offered`, `mcp`, `calls`, `answer`, `finished`, `is_error`, `subtype`, `session` |
| `tokens(session)` | Total tokens, or `None` |

`guard.py` reads Grok's and Claude's event spellings and answers with
`{"decision": "allow"|"deny"}`. A CLI that needs another reply shape needs that added there, with
tests.

## Done when

- Unit tests cover its tool names (allowed and denied).
- `pitcrew.py selftest --cli <name>` passes.
- Breaking the guard on purpose blocks every call.

## Candidates

OpenCode with a zero-retention free model is the first worth checking. Its permission system is not
Grok's hook, so step 2 is the open question.
