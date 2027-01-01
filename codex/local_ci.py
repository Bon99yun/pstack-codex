"""Plan Ubuntu checks or check a commit range on a trusted Mac. Never run this from a Git hook."""
import argparse
import os
import posixpath
import re
import shlex
import signal
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import unquote, urlsplit

REMOTE = "personal-pstack"
URL = "https://github.com/Bon99yun/pstack-codex.git"
BRANCH = "refs/heads/main"
LINUX_PATHS = "codex/ci/linux-paths.txt"
ZERO = "0" * 40


def git(*args):
    return subprocess.check_output(["git", *args]).decode("utf-8", "surrogateescape").rstrip("\n")


def changed(base, head):
    # Both sides of moves count. No quoting, whitespace splitting or last-commit shortcut.
    if base == ZERO:
        raw = git("ls-tree", "-r", "--name-only", "-z", head)
    else:
        raw = git("diff", "--no-renames", "--name-only", "-z", base, head, "--")
    return raw.split("\0")[:-1]


def guide(name):
    return (name in {"README.md", "codex/README.md", "pstack/README.md"} or
            (name.startswith(("docs/", "codex/docs/", "pstack/docs/"))
             and name.endswith((".md", ".rst", ".txt")) and not name.endswith("/SKILL.md")))


def check_guides(head, names):
    # Recheck both entry points even for a deletion or move.
    tracked = set(git("ls-tree", "-r", "--name-only", "-z", head).split("\0"))
    guides = {name for name in names if guide(name) and name.endswith(".md") and name in tracked}
    for name in sorted(guides | {"README.md", "codex/README.md"}):
        body = git("show", f"{head}:{name}")
        if not body.startswith("# ") or len(re.findall(r"^```", body, re.MULTILINE)) % 2:
            raise SystemExit(f"{name}: check the title and fenced examples")
        for link in re.findall(r"\]\(([^()\s]+)\)", body):
            url = urlsplit(link)
            path = unquote(url.path)
            if url.netloc == "github.com" and re.match(
                    r"^/Bon99yun/pstack-codex/(blob|tree)/main/", path):
                path = path.split("/", 5)[5]
            elif not url.scheme and not url.netloc and path:
                path = posixpath.normpath(posixpath.join(posixpath.dirname(name), path))
            else:
                continue
            if path:
                git("cat-file", "-e", f"{head}:{path.rstrip('/')}")


def site_versions(text):
    """Find release and CLI versions. ASCII boundaries also catch one followed by a Korean particle."""
    prose = re.sub(r"<style.*?</style>|<[^>]*>", " ", text, flags=re.DOTALL)
    full = r"-codex\.\d+|(?<![\d.])\d+\.\d+\.\d+(?!\.?\d)"
    # Attributes such as a meta description can name a full version. Short forms there are decimals.
    attributes = " ".join(re.findall(r'\b(?:content|alt|title|aria-label)="([^"]*)"', text))
    return re.findall(full + r"|(?<=[\s(*])\.\d{2}(?!\d|\.\d|%)", prose) + re.findall(full, attributes)


def check_readmes(head):
    # codex/README.md still required CLI 0.177.4 after .18 and .19 added 0.180.0.
    for name in ("README.md", "codex/README.md"):
        for number, line in enumerate(git("show", f"{head}:{name}").splitlines(), 1):
            found = undated_cli(line)
            if found:
                raise SystemExit(f"{name}:{number}: remove CLI version {found[0]} or name the release that added it. "
                                 "Supported CLIs live in codex/docs/arena.md")


def undated_cli(line):
    """Find CLI versions outside a release note. A line that names its plugin release stays true."""
    return [] if re.search(r"-codex\.\d+", line) else re.findall(r"(?<![\w.-])v?(0\.\d{3}\.\d+)(?!\d)", line, re.ASCII)


def check_site(head):
    # The site stayed on .15 through .16, .18 and .19. Installation always uses main.
    # Run for every scope, since a change to the site alone skips the test suites.
    pages = [name for name in git("ls-tree", "-r", "--name-only", "-z", head, "--", "docs").split("\0")
             if name.endswith((".html", ".md", ".svg", "llms.txt"))]
    for name in pages:
        found = site_versions(git("show", f"{head}:{name}"))
        if found:
            raise SystemExit(f"{name}: remove version {found[0]}. The release lives only in "
                             "codex/pstack/.codex-plugin/plugin.json, supported CLIs in codex/docs/arena.md")


def linux_paths(head):
    patterns = git("show", f"{head}:{LINUX_PATHS}").splitlines()
    if not patterns or not all(re.fullmatch(r"!?[a-zA-Z0-9_./*-]+", p) for p in patterns):
        raise SystemExit(f"Unsupported path pattern in {LINUX_PATHS}")
    return patterns


def github_scope(base, head):
    # A new branch or a force push can leave the previous tip unavailable.
    if not re.fullmatch("[0-9a-f]{40}", base) or base == ZERO or subprocess.run(
            ["git", "cat-file", "-e", f"{base}^{{commit}}"], stderr=subprocess.DEVNULL, check=False).returncode:
        print("Previous tip unavailable, running all Ubuntu checks", file=sys.stderr)
        return "full"
    return scope(changed(base, head), linux_paths(head))


def linux(name, patterns):
    selected = False
    for pattern in patterns:
        glob = re.escape(pattern.lstrip("!")).replace(r"\*\*", ".*").replace(r"\*", "[^/]*")
        if re.fullmatch(glob, name, re.DOTALL):
            selected = not pattern.startswith("!")
    return selected


def scope(names, patterns, full=False):
    if full or any(linux(name, patterns) for name in names):
        return "full"
    return "docs" if all(map(guide, names)) else "feature"


def run_suites(head, level):
    # Clone only local objects into a clean directory. Keep the history used by
    # upgrade tests, without reading untracked modules or a user's CLI profile.
    # The Darwin sandbox can read /tmp. Keep the sibling-file denial probe
    # outside that shared tree even when a calling shell overrides TMPDIR.
    private_tmp = subprocess.check_output(["/usr/bin/getconf", "DARWIN_USER_TEMP_DIR"], text=True).strip()
    with tempfile.TemporaryDirectory(prefix="ps-", dir=private_tmp) as tmp:
        root = Path(tmp).resolve()
        checkout = root / "src"
        home = root / "home"
        (home / "codex").mkdir(parents=True)
        path = "/opt/homebrew/opt/openjdk@21/bin:/usr/local/opt/openjdk@21/bin"
        path += ":/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
        env = {"HOME": str(home), "CODEX_HOME": str(home / "codex"), "PATH": path,
               "LANG": "en_US.UTF-8", "CI": "true", "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0"}
        subprocess.run(["git", "clone", "--quiet", "--no-tags", "--template=", "--no-checkout",
                        "--local", "--no-hardlinks", ".", checkout], env=env, check=True)
        subprocess.run(["git", "-C", checkout, "read-tree", "--reset", "-u", head], env=env, check=True)
        rustup = Path.home() / ".cargo/bin/rustup"
        if rustup.is_file():
            rustc = subprocess.check_output([rustup, "which", "rustc"], cwd=root, text=True,
                                            env=dict(env, RUSTUP_HOME=str(Path.home() / ".rustup")))
            env["PATH"] = f"{Path(rustc.strip()).parent}:{path}"
        env["UV_PYTHON_INSTALL_DIR"] = str(Path.home() / ".local/share/uv/python")
        (root / "tmp").mkdir(mode=0o700)
        env["TMPDIR"] = str(root / "tmp")
        if "PSTACK_CI_JOBS" in os.environ:
            env["PSTACK_CI_JOBS"] = os.environ["PSTACK_CI_JOBS"]
        if level == "full":
            cache = Path(git("rev-parse", "--git-path", "pstack-ci-tools")).absolute()
            cache.mkdir(exist_ok=True, mode=0o700)
            if cache.is_symlink() or cache.stat().st_uid != os.getuid() or cache.stat().st_mode & 0o077:
                raise SystemExit("Expected a private worktree tool cache")
            env["PSTACK_TOOL_CACHE"] = str(cache)
        # Closing stdin tells the scheduler to drain its guards before removing
        # the checkout. Keep terminal signals away from the guards and tests.
        command = ["uv", "--no-config", "--no-cache", "run", "--no-project", "--isolated",
                   "--no-python-downloads", "--python", "3.13", "--no-build",
                   "--with-requirements", "codex/requirements-ci.txt",
                   "/bin/bash", "codex/ci.sh", "local", level]
        with subprocess.Popen(command, cwd=checkout, env=env, stdin=subprocess.PIPE, start_new_session=True) as proc:
            try:
                if proc.wait():
                    raise subprocess.CalledProcessError(proc.returncode, command)
            finally:
                proc.stdin.close()
                try:
                    proc.wait(timeout=12)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait()


def remote_tip():
    if any(git("remote", "get-url", *opts, "--all", REMOTE) != URL for opts in ([], ["--push"])):
        raise SystemExit("Expected only the personal HTTPS fork for fetch and push")
    return (git("ls-remote", "--refs", REMOTE, BRANCH).split() or [ZERO])[0]


def hook(install):
    if sys.platform != "darwin" or git("symbolic-ref", "HEAD") != BRANCH:
        raise SystemExit("Install or remove the gate on the main Mac worktree")
    if subprocess.run(["git", "config", "--get", "core.hooksPath"], check=False,
                      stdout=subprocess.DEVNULL).returncode != 1:
        raise SystemExit("Custom hooks path. Keep it and use the explicit check command.")
    target = Path(git("rev-parse", "--git-path", "hooks/pre-push"))
    script = Path("codex/pre-push").read_text().replace("@WORKTREE@", shlex.quote(str(Path.cwd())))
    if target.parent.is_symlink():
        raise SystemExit("Redirected hooks directory. Left it in place.")
    if install:
        target.parent.mkdir(exist_ok=True)
        with target.open("x") as out:
            out.write(script)
        target.chmod(0o700)
    elif not target.is_symlink() and target.read_text() == script:
        target.unlink()
    else:
        raise SystemExit("Hook differs. Left it in place.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["github", "plan", "auto", "full", "push", "install-hook", "remove-hook"])
    parser.add_argument("--base", help="local comparison ref for plan or auto")
    args = parser.parse_args()
    if args.mode == "github":
        check_site(os.environ["GITHUB_SHA"])
        check_readmes(os.environ["GITHUB_SHA"])
        print(github_scope(os.environ.get("BEFORE", ""), os.environ["GITHUB_SHA"]))
        return
    if args.mode in {"install-hook", "remove-hook"}:
        return hook(args.mode == "install-hook")
    if args.base and args.mode not in {"plan", "auto"}:
        parser.error("--base is for plan or auto")
    head = git("rev-parse", "HEAD")
    base = (git("rev-parse", "--verify", "--end-of-options", args.base + "^{commit}")
            if args.base else remote_tip())
    if base != ZERO:
        subprocess.run(["git", "merge-base", "--is-ancestor", base, head], check=True)
    names = changed(base, head)
    level = scope(names, linux_paths(head), args.mode == "full" or base == ZERO)
    print(f"{base}..{head} ({len(names)} files) Mac: {level}", flush=True)
    if args.mode == "plan" or (head == base and args.mode != "full"):
        return
    if sys.platform != "darwin" or git("status", "--porcelain"):
        raise SystemExit("Run on a Mac with reviewed, committed changes and a clean tree")
    if base != ZERO:
        subprocess.run(["git", "diff", "--check", base, head, "--"], check=True)
    check_guides(head, names)
    check_site(head)
    check_readmes(head)
    # A cancelled or failed recheck must not leave this HEAD authorised by
    # a previous run. The installed gate still only reads an atomic receipt.
    receipt = Path(git("rev-parse", "--git-path", "pstack-ci-checked"))
    if not receipt.is_symlink() and receipt.is_file() and receipt.read_bytes().split()[1:2] == [head.encode()]:
        receipt.unlink()
    if level != "docs":
        run_suites(head, level)
    if git("rev-parse", "HEAD") != head:
        raise SystemExit("HEAD changed during checks")
    with tempfile.NamedTemporaryFile(dir=receipt.parent, mode="w", delete=False) as result:
        result.write(f"{base} {head} {level}\n")
    os.replace(result.name, receipt)
    print(f"Mac {level} checks passed for {head}", flush=True)
    if args.mode == "push":
        if remote_tip() != base:
            raise SystemExit("Remote changed during checks. Fetch and review the new range.")
        subprocess.run(["git", "push", "--no-follow-tags", REMOTE, f"{head}:{BRANCH}"], check=True)


if __name__ == "__main__":
    def stop(signum, _frame):
        raise SystemExit(128 + signum)

    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, stop)
    try:
        main()
    except subprocess.CalledProcessError as exc:
        raise SystemExit(f"{exc.cmd[0]} failed with exit {exc.returncode}. Check the output above.") from None
