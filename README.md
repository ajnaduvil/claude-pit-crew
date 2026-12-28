# claude-pit-crew

**Claude plans and reviews. Another coding CLI does the routine work.**

A [Claude Code](https://claude.com/claude-code) skill for people who pay for Claude and also have a second coding
agent. You ask Claude for something routine, such as tests for a module. Claude writes a short brief, hands it to the
other CLI in a locked-down folder, reads the diff, applies it and runs your tests.

```
you -> Claude -> brief + named files -> [ throwaway folder: Grok edits ]
                                               |
you <- Claude runs tests <- apply <- Claude reads the diff
```

**Supported today:** Grok Build. The layout is made for [adding other CLIs](skills/pit-crew/references/adding-a-cli.md).

> Early personal project. Tested with Grok CLI 2.0.25 on **Windows 11** only; macOS and Linux are untested.
> Not affiliated with Anthropic, xAI or Cursor.

## What you need

- Claude Code
- Python 3.12 or newer, and git, both on your `PATH`
- [Grok Build CLI](https://x.ai/cli), installed and signed in, on a plan that reports usage

## Install

**1. Install Grok Build and sign in** (skip if `grok --version` already works). These are xAI's install commands; check
their site if they have changed.

```powershell
irm https://x.ai/cli/install.ps1 | iex            # Windows
```

```bash
curl -fsSL https://x.ai/cli/install.sh | bash     # macOS, Linux
```

Then open a new terminal and run `grok login`.

**2. Get this repository** and keep it somewhere permanent: the skill is linked to it, not copied.

```powershell
git clone https://github.com/ajnaduvil/claude-pit-crew.git
cd claude-pit-crew
```

**3. Link the skill into Claude Code.**

Windows:

```powershell
powershell -ExecutionPolicy Bypass -File install.ps1
```

macOS / Linux (untested):

```bash
mkdir -p ~/.claude/skills && ln -s "$PWD/skills/pit-crew" ~/.claude/skills/pit-crew
```

**4. Run the self-test.** It asks Grok to break each rule and checks that it could not. It takes under a minute and a
little of your quota.

```powershell
python "$HOME/.claude/skills/pit-crew/scripts/pitcrew.py" selftest
```

```
  ok   outside read refused
  ok   read-only file edit refused
  ok   unlisted new file refused
  ok   outside text never seen
  ok   no other file touched
  ok   every tool call guarded
  ok   allowed edit worked
self-test PASSED for grok 2.0.25 ...
```

On macOS and Linux, type `python3` instead of `python`.

**5. Restart Claude Code** so it picks up the new skill.

## Use it

In each project you delegate from, say what must never be sent. Create `.claude/pit-crew.json`:

```json
{ "private": ["notes", "data", "*.local.*"] }
```

These are folders, files or wildcard patterns, relative to the project root. An empty list is allowed; a missing file
is not. `.env` files, keys, cookie and session files and everything git ignores are always refused.

Then just ask Claude:

- "Let Grok write unit tests for `src/format.ts`."
- "Give the docstrings in `utils/` to the pit crew."
- "Let Grok look up what changed in the latest release of this library."
- "How much Grok do I have left?"

Claude may also offer to delegate on its own when a task is small, mechanical and easy to check.

Grok runs as `grok-4.7` at high reasoning effort. Fast variants are refused, as they use more of your quota.

**Good tasks:** tests for simple functions, the same edit across a few files, docstrings, fixtures, format conversions.
**Keep in Claude:** design, hard bugs, anything where a wrong answer is hard to spot.

## Commands

Claude runs these for you. To run them yourself, from the project root:

```powershell
$pc = "$HOME/.claude/skills/pit-crew/scripts/pitcrew.py"
python $pc usage                                  # plan percent used, reset date, extra spend
python $pc run --brief brief.md --change tests/test_x.py --read src/x.py
python $pc research --brief question.md            # web only, no project files
python $pc diff <run>                             # read what changed
python $pc apply <run>                            # copy it into the project
python $pc verdict <run> pass                     # pass, fixed or redone
python $pc stats                                  # is delegating paying off
```

In bash, set `pc="$HOME/..."` without the leading `$`. `brief.md` is plain text saying what to do and when it is done;
there is a template in [SKILL.md](skills/pit-crew/SKILL.md).

## What it controls, and what it does not

| Controlled | Not controlled |
|---|---|
| Which files leave the project | What the provider does with them |
| What the model can read and write | What the CLI program itself can do on your machine |
| What reaches your project | How good the model is |
| Spend: stops at 90% of the plan, or once pay-as-you-go spend starts | Other things using the same account |

- **Your code is sent to the provider.** Read their data terms and turn on privacy mode if you want it. Do not use this
  on code you are not allowed to share.
- The CLI is closed software running under your account. The guard limits what its *model* does.
- Trust your tests and your own reading of the diff, not the CLI's "done".

**Web research** is a separate mode: web search and page fetch only, with no project files and no addresses on your
PC or local network, so your code and untrusted web pages never meet in one run. Treat its answers as unverified.

## If it refuses

| Message | What to do |
|---|---|
| `no private-file list for this repo` | Create `.claude/pit-crew.json` |
| `no passing self-test for ...` | Run `selftest`; it is needed again after every Grok update |
| `plan is ...% used` or `pay-as-you-go spend has started` | Wait for the plan to reset |
| `could not read plan usage` | Sign in with `grok login`. API-key billing is untested |
| `... changed in the repo since the CLI got its copy` | Run the task again |
| `another delegated run is active` | Wait; only one run at a time |

A failed self-test or an `UNSAFE` run means a control did not hold. Stop using it and
[open an issue](https://github.com/ajnaduvil/claude-pit-crew/issues).

## Uninstall

Remove the link, which leaves the repository alone:

```powershell
(Get-Item "$HOME/.claude/skills/pit-crew").Delete()     # Windows
```

```bash
rm ~/.claude/skills/pit-crew                            # macOS, Linux
```

Run data is in `~/.claude-pit-crew`; delete it if you like. The self-test also added one trusted folder under that path
to `~/.grok/trusted_folders.toml`.

## Develop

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
