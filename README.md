# claude-pit-crew

A Claude Code skill: Claude plans and reviews, other coding CLIs do the routine work.

Claude writes a short brief and names the files. The other CLI works in a throwaway folder holding
only those files, with a hook that blocks everything else. Claude reads the diff, applies it and
runs the tests.

**CLIs supported:** Grok Build (tested with 2.0.25 on Windows 11). Others can be added, see
[adding-a-cli.md](skills/pit-crew/references/adding-a-cli.md).

This is an early personal project, tested on Windows only; run the self-test before you rely on it.
It is not affiliated with Anthropic, xAI or Cursor.

## Install

Needs Python 3.12+, git, and the CLI installed and signed in.

```powershell
.\install.ps1
```

This links `skills\pit-crew` into `~\.claude\skills`, so edits here take effect at once. Then run
the self-test once:

```powershell
python "$HOME\.claude\skills\pit-crew\scripts\pitcrew.py" selftest
```

In a repo you delegate from, add `.claude/pit-crew.json` listing what must never be sent:

```json
{ "private": ["notes", "data", "*.local.*"] }
```

Then ask Claude, for example, "let Grok write the tests for this module".

## What it controls

| Controlled | Not controlled |
|---|---|
| Which files leave the repo | What the provider does with them |
| What the model can read and write | What the CLI program itself does on your machine |
| What reaches your repo | How good the model is |
| Spend: stops at 90% of the plan or any pay-as-you-go | |

Data about runs stays in `~/.claude-pit-crew` (box, one folder per run, `ledger.jsonl`).

## Layout

```
skills/pit-crew/SKILL.md          what Claude follows
skills/pit-crew/scripts/          pitcrew.py (runner), guard.py (hook), backends/
skills/pit-crew/references/       adding another CLI
tests/                            no model needed
```

```powershell
python -m unittest discover -s tests
```

## License

[MIT](LICENSE)
