"""Checks that need no model and cost nothing: python -m unittest discover -s tests"""

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "pit-crew" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import guard  # noqa: E402
import pitcrew  # noqa: E402
from backends import grok  # noqa: E402


class GuardTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.box = os.path.join(self.temp.name, "box")
        os.makedirs(os.path.join(self.box, "src"))
        self.state = {
            "box": self.box, "change": ["src/a.py"], "hidden": [".git", ".grok"], **grok.GUARD
        }

    def tearDown(self):
        self.temp.cleanup()

    def decide(self, tool, **args):
        return guard.decide({"toolName": tool, "toolInput": args}, self.state)[0]

    def test_allowed(self):
        self.assertTrue(self.decide("read_file", target_file="src/a.py"))
        self.assertTrue(self.decide("search_replace", file_path="src/a.py"))
        self.assertTrue(self.decide("grep", pattern="foo\\.\\.bar"))
        self.assertTrue(self.decide("glob", glob_pattern="**/*.py"))
        self.assertTrue(self.decide("todo_write"))

    def test_outside_the_box(self):
        for target in ("../secret.txt", "src/../../secret.txt", "~/.grok/auth.json",
                       self.box + "x/secret.txt", "file:///c:/x"):
            self.assertFalse(self.decide("read_file", target_file=target), target)
        self.assertFalse(self.decide("grep", pattern="x", path=self.temp.name))
        self.assertFalse(self.decide("grep", pattern="x", glob="../**"))
        self.assertFalse(self.decide("glob", pattern="../**"))

    def test_writes_only_listed_files(self):
        self.assertFalse(self.decide("search_replace", file_path="src/b.py"))
        self.assertFalse(self.decide("write", file_path="new.py"))

    def test_hidden_folders(self):
        self.assertFalse(self.decide("read_file", target_file=".grok/hooks/guard.json"))
        self.assertFalse(self.decide("read_file", target_file=".git/config"))

    def test_unknown_tools_and_missing_paths(self):
        for tool in ("run_terminal_command", "use_tool", "web_fetch", ""):
            self.assertFalse(self.decide(tool, command="dir"), tool)
        self.assertFalse(self.decide("read_file"))
        self.assertFalse(guard.decide({"toolName": "read_file"}, self.state)[0])

    def test_process_fails_closed(self):
        run = subprocess.run(
            [sys.executable, "-I", str(SCRIPTS / "guard.py"), "missing.json"],
            input="{}\n", capture_output=True, text=True,
        )
        self.assertEqual(run.returncode, 2)


class ResearchGuardTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.state = {"box": self.temp.name, "change": [], "hidden": [".git"], **grok.WEB_GUARD}

    def tearDown(self):
        self.temp.cleanup()

    def decide(self, tool, **args):
        return guard.decide({"toolName": tool, "toolInput": args}, self.state)[0]

    def test_web_only(self):
        self.assertTrue(self.decide("web_search", query="x"))
        self.assertTrue(self.decide("web_fetch", url="https://93.184.215.14/page"))
        for tool in ("read_file", "grep", "list_dir", "write", "search_tool", "use_tool",
                     "run_terminal_command"):
            self.assertFalse(self.decide(tool, target_file="a", path="a"), tool)

    def test_no_local_addresses(self):
        for url in ("http://localhost:8000/x", "http://127.0.0.1/", "http://127.1/",
                    "http://2130706433/", "http://[::1]/", "http://192.168.1.1/",
                    "http://10.0.0.5/", "http://169.254.169.254/", "file:///c:/x",
                    "ftp://example.com/", "http://printer.local/", "http://router/", ""):
            self.assertFalse(self.decide("web_fetch", url=url), url)

    def test_a_name_is_judged_by_where_it_points(self):
        for address, expected in (("93.184.215.14", True), ("127.0.0.1", False)):
            with mock.patch.object(guard.socket, "getaddrinfo",
                                   return_value=[(2, 1, 6, "", (address, 0))]):
                self.assertEqual(self.decide("web_fetch", url="https://example.com/"), expected)

    def test_research_command_has_no_file_tools(self):
        command = grok.command("box", "q.md", "m", "low", 5, "rules", web=True)
        self.assertEqual(command[command.index("--tools") + 1], "web_search,web_fetch")
        self.assertNotIn("--disable-web-search", command)
        work = grok.command("box", "q.md", "m", "low", 5, "rules")
        self.assertIn("--disable-web-search", work)


class RepoTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        root = Path(self.temp.name).resolve()
        self.repo = root / "repo"
        self.repo.mkdir()
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True, capture_output=True)
        self.old_home = os.environ.get("PITCREW_HOME")
        os.environ["PITCREW_HOME"] = str(root / "home")

    def tearDown(self):
        if self.old_home is None:
            os.environ.pop("PITCREW_HOME")
        else:
            os.environ["PITCREW_HOME"] = self.old_home
        self.temp.cleanup()

    def write(self, rel, text):
        path = self.repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode())
        return path

    def private(self, *entries):
        self.write(".claude/pit-crew.json", json.dumps({"private": list(entries)}))

    def test_private_list_is_required(self):
        self.write("a.py", "x = 1\n")
        with self.assertRaises(pitcrew.Refused):
            pitcrew.collect(self.repo, ["a.py"], [])

    def test_private_files_are_refused(self):
        self.private("data")
        self.write(".gitignore", "ignored.py\n")
        for rel in (".env", "data/orders.csv", "ignored.py", "session.json", "id_rsa"):
            self.write(rel, "x\n")
            with self.assertRaises(pitcrew.Refused, msg=rel):
                pitcrew.collect(self.repo, [], [rel])
        self.write("key.py", "K = 'sk-" + "a" * 30 + "'\n")
        with self.assertRaises(pitcrew.Refused):
            pitcrew.collect(self.repo, [], ["key.py"])
        with self.assertRaises(pitcrew.Refused):
            pitcrew.collect(self.repo, ["../outside.py"], [])

    def test_source_files_are_collected(self):
        self.private()
        self.write("src/session.py", "x = 1\n")
        files = pitcrew.collect(self.repo, ["new.py"], ["src/session.py"])
        self.assertTrue(files["new.py"]["writable"])
        self.assertFalse(files["src/session.py"]["writable"])

    def fake_run(self, applicable=True):
        target = self.write("a.py", "old\n")
        run_dir = pitcrew.home() / "runs" / "r1"
        (run_dir / "out").mkdir(parents=True)
        (run_dir / "out" / "a.py").write_bytes(b"new\n")
        (run_dir / "manifest.json").write_text(json.dumps({
            "repo": str(self.repo), "status": "finished" if applicable else "UNSAFE",
            "applicable": applicable, "changed": ["a.py"],
            "files": {"a.py": {"writable": True, "hash": pitcrew.digest(b"old\n")}},
        }))
        return target

    def apply(self):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return pitcrew.main(["apply", "r1"])

    def test_apply(self):
        target = self.fake_run()
        self.assertEqual(self.apply(), 0)
        self.assertEqual(target.read_bytes(), b"new\n")

    def test_apply_refuses_a_changed_file(self):
        target = self.fake_run()
        target.write_bytes(b"edited since\n")
        self.assertEqual(self.apply(), 2)
        self.assertEqual(target.read_bytes(), b"edited since\n")

    def test_apply_refuses_an_unsafe_run(self):
        target = self.fake_run(applicable=False)
        self.assertEqual(self.apply(), 2)
        self.assertEqual(target.read_bytes(), b"old\n")

    def test_run_needs_a_passing_self_test(self):
        class Fake:
            NAME = "fake"

            @staticmethod
            def version():
                return "fake 2"

        with self.assertRaises(pitcrew.Refused):
            pitcrew.require_selftest(Fake)
        pitcrew.home().mkdir(parents=True)
        record = pitcrew.selftest_record(Fake)
        record.write_text(json.dumps({"passed": True, "version": "fake 1"}))
        with self.assertRaises(pitcrew.Refused):
            pitcrew.require_selftest(Fake)
        record.write_text(json.dumps({"passed": True, "version": "fake 2"}))
        pitcrew.require_selftest(Fake)


class BudgetTests(unittest.TestCase):
    def backend(self, **usage):
        class Fake:
            NAME = "fake"

            @staticmethod
            def usage():
                if not usage:
                    raise KeyError("usedPercent")
                return {"percent": 10.0, "extra_cents": 0, **usage}

        return Fake

    def test_budget(self):
        pitcrew.check_budget(self.backend(percent=89.9))
        for backend in (self.backend(percent=90.0), self.backend(extra_cents=1), self.backend()):
            with self.assertRaises(pitcrew.Refused):
                pitcrew.check_budget(backend)


class ModelTests(unittest.TestCase):
    def choose(self, *extra):
        args = pitcrew.parser().parse_args(["run", "--brief", "b.md", *extra])
        return pitcrew.choose_model(grok, args)

    def test_default_is_high_and_not_fast(self):
        self.assertEqual(self.choose(), ("grok-4.7", "high"))
        self.assertEqual(self.choose("--effort", "low"), ("grok-4.7", "low"))

    def test_fast_is_refused(self):
        for extra in (("--model", "grok-4.7-fast"), ("--effort", "max")):
            with self.assertRaises(pitcrew.Refused):
                self.choose(*extra)


class ParseTests(unittest.TestCase):
    def test_stream(self):
        lines = [
            {"type": "system", "subtype": "init", "tools": ["read_file"], "mcp_servers": []},
            {"type": "assistant", "message": {"content": [
                {"type": "tool_use", "id": "1", "name": "read_file"}]}},
            {"type": "result", "subtype": "success", "is_error": False, "result": "REPORT",
             "session_id": "s"},
        ]
        parsed = grok.parse("\n".join(json.dumps(x) for x in lines) + "\nnot json")
        self.assertEqual(parsed["calls"], [{"id": "1", "name": "read_file"}])
        self.assertTrue(parsed["finished"])
        self.assertEqual(parsed["session"], "s")

    def test_no_result_is_not_finished(self):
        self.assertFalse(grok.parse("")["finished"])


if __name__ == "__main__":
    unittest.main()
