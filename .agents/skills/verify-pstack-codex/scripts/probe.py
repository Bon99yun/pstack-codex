#!/usr/bin/env -S python3 -IB
"""Exercise one local CLI journey. Keep only its sanitized transcript."""
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if Path.cwd() != ROOT or not __debug__ or not sys.flags.isolated:
    sys.exit("Run from the checkout root with python3 -IB and assertions enabled.")
sys.path.insert(0, str(ROOT / "codex"))
import verify


def doctor(plugin):
    assert shutil.which("codex") and shutil.which("git")
    market = json.loads((ROOT / ".agents/plugins/marketplace.json").read_text())
    entry, = [p for p in market["plugins"] if p["name"] == "pstack"]
    assert market["name"] == "pstack-codex" and entry["source"] == {"source": "local", "path": "./codex/pstack"}
    verify.port.build(plugin, check=True)
    verify.check_files(plugin)
    print("Doctor OK", json.loads((plugin / ".codex-plugin/plugin.json").read_text())["version"])


def git_state():
    git = ["git", "-c", "core.fsmonitor=false"]
    refs = subprocess.check_output(git + ["show-ref", "--head"])
    status = subprocess.check_output(git + ["status", "--porcelain=v1", "-z", "-uall"])
    digest = hashlib.sha256(refs + b"\0" + status).hexdigest()
    print("Git refs + status SHA256", digest)
    return digest


def prompts(work, cache):
    question = "Explain the save path from its entry point. No agents. Read only."
    for prompt, names in [(question, []), ("$pstack:how " + question, ["how"]),
                          ("$pstack:how 저장 경로와 $pstack:why 결정 이유를 읽기 전용으로 확인", ["how", "why"]),
                          ("$pstack:not-a-skill inspect the project", [])]:
        print("verify.invoke -> codex exec (loopback)", repr(prompt))
        payload = verify.invoke(work, os.environ, prompt)
        loaded = sorted(re.findall(r"<name>pstack:([\w-]+)</name>", payload))
        print("exit=0, stdout contains fixture, injected=", loaded)
        assert loaded == names
        for name in ("how", "why"):
            skill = cache / "skills" / name / "SKILL.md"
            body = json.dumps(skill.read_text().strip(), ensure_ascii=False)[1:-1]
            assert (body in payload) == (name in names)
            assert (f"<path>{skill}</path>" in payload) == (name in names)
    assert not list(work.iterdir())
    print("Body and path checks passed, work empty")


def exercise(feature, scratch):
    work = scratch / "work"
    work.mkdir()
    for key in ("HOME", "CODEX_HOME", "TMPDIR"):
        folder = scratch / key
        folder.mkdir()
        os.environ[key] = str(folder)

    def run(*args, code=0):
        def clean(value):
            return value.replace(str(ROOT), "$ROOT").replace(str(scratch), "$RUN")
        print("$", clean(shlex.join(map(str, args))))
        result = subprocess.run(args, cwd=work, capture_output=True, text=True, timeout=60)
        print(f"exit={result.returncode} stderr={clean(result.stderr.strip())!r}")
        print("stdout>", clean(result.stdout.strip()))
        assert result.returncode == code
        return result.stdout.strip()

    def plugin(*args):
        return run("codex", "plugin", *args)

    def listed(installed):
        data = json.loads(plugin("list", "--marketplace", "pstack-codex", "--available", "--json"))
        row, = data["installed" if installed else "available"]
        assert row["pluginId"] == verify.PLUGIN and row["enabled"] is installed
        assert row["installed"] is installed and row["source"] == {"source": "local", "path": str(verify.port.DEST)}
        assert not data["available" if installed else "installed"]

    print("Launch", feature)
    run("git", "-C", ROOT, "rev-parse", "HEAD")
    run("codex", "--version")
    assert not json.loads(plugin("marketplace", "list", "--json"))["marketplaces"]
    plugin("marketplace", "add", ROOT)
    listed(False)
    info = json.loads(plugin("add", verify.PLUGIN, "--json"))
    cache = Path(info["installedPath"]).resolve(strict=True)
    assert cache.is_relative_to(scratch / "CODEX_HOME") and info["pluginId"] == verify.PLUGIN
    assert info["version"] == json.loads((verify.port.DEST / ".codex-plugin/plugin.json").read_text())["version"]
    if feature == "install":
        plugin("add", verify.PLUGIN)
    assert "installed, enabled" in plugin("list", "--marketplace", "pstack-codex")
    listed(True)
    verify.check_server(work, os.environ, cache)
    doctor(cache)
    print("Ready", feature)

    if feature == "prompts":
        prompts(work, cache)
    elif feature == "locate":
        saved = shutil.copyfile(cache / "scripts/locate.py", scratch / "locate.py")
        for script in (verify.port.DEST / "scripts/locate.py", cache / "scripts/locate.py", saved):
            locator = ("python3", "-IB", script)
            assert Path(run(*locator)) == cache / "scripts/pstack_codex.py"
            assert Path(run(*locator, "--root")) == cache
            assert Path(run(*locator, "--skill", "statechart")) == cache / "skills/statechart"
            for bad in ("missing", "pstack:statechart", "../statechart"):
                assert not run(*locator, "--skill", bad, code=1)
    elif feature == "log":
        helper = cache / "skills/show-me-your-work/scripts/log.sh"
        log = work / "결정 기록.tsv"
        assert not log.exists()
        print("Log absent")
        run(helper, log.name, "read", "=no", "a\tb", "proof", "ok")
        first = log.read_text()
        print(first)
        assert first.startswith("ts\tphase\tdecision\twhy\tevidence\tresult\n")
        assert first.endswith("\tread\t'=no\ta b\tproof\tok\n")
        run(helper, log.name, "check", "next", "why", "proof", "ok")
        saved = log.read_text()
        print(saved)
        assert saved.startswith(first) and len(saved.splitlines()) == 3
        assert saved.endswith("\tcheck\tnext\twhy\tproof\tok\n")
        (work / "redirect").symlink_to(log)
        run(helper, "redirect", "check", "bad", "why", "proof", "ok", code=1)
        assert log.read_text() == saved
        print("Redirect rejected, original unchanged")

    plugin("remove", verify.PLUGIN)
    assert not cache.exists()
    print("Cache absent")
    listed(False)
    if feature == "locate":
        assert not run("python3", "-IB", saved, "--root", code=1)
    plugin("marketplace", "remove", "pstack-codex")
    assert not json.loads(plugin("marketplace", "list", "--json"))["marketplaces"]


if len(sys.argv) != 2 or sys.argv[1] not in ("doctor", "install", "prompts", "locate", "log"):
    sys.exit("Usage: probe.py doctor|install|prompts|locate|log")
path = os.environ["PATH"]
os.environ.clear()
os.environ.update(PATH=path, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_OPTIONAL_LOCKS="0",
                  GIT_ALLOW_PROTOCOL="file", GIT_TERMINAL_PROMPT="0", NO_PROXY="127.0.0.1,localhost",
                  HTTP_PROXY="http://127.0.0.1:1", HTTPS_PROXY="http://127.0.0.1:1")
if sys.argv[1] == "doctor":
    doctor(verify.port.DEST)
else:
    with tempfile.NamedTemporaryFile("w", dir="/tmp", prefix="pstack-proof-", suffix=".txt",
                                     delete=False, buffering=1) as proof:
        print(proof.name, flush=True)
        with redirect_stdout(proof):
            doctor(verify.port.DEST)
            before = git_state()
            session = tempfile.TemporaryDirectory(dir="/tmp", prefix="pstack-run-")
            try:
                with session as directory:
                    exercise(sys.argv[1], Path(directory).resolve())
            finally:
                print("Cleanup scratch absent =", not Path(session.name).exists())
                assert git_state() == before
            assert not Path(session.name).exists()
            print("PASS", sys.argv[1])
