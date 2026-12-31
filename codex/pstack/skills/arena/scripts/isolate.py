"""Constrain one verified native client for an approved arena review."""

import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

from ballot import require, unique

# No project, user settings, plugin cache, previous temp files or parent pipes.
# Only the official client uses its existing login. No credential handling here.
POLICY = """
(version 1)
(allow default)
(deny process-exec (with no-report))
(allow process-exec (literal (param "BIN")))
(deny file-write* (with no-report))
(deny file-read* (with errno 2) (with no-report))
(allow file-read-metadata (vnode-type DIRECTORY))
(allow file-read* (subpath "/System") (subpath "/usr") (subpath "/bin")
       (subpath "/sbin") (subpath "/private/etc") (subpath "/Library")
       (subpath "/private/var/db") (subpath "/private/var/run")
       (subpath "/private/var/select") (literal "/") (literal "/etc") (literal "/var") (literal "/tmp"))
(deny file-read* (subpath (param "PROJECT")) (with errno 2) (with no-report))
(allow file-read* (literal (param "BIN")) (subpath (param "WORK")))
(allow file-read* file-write* (subpath "/dev") (subpath (param "TMP")))
"""
OPENAI = """
(allow file-read* (literal (string-append (param "PROFILE") "/auth.json"))
       (literal (string-append (param "PROFILE") "/installation_id")))
(allow file-write-data (literal (string-append (param "PROFILE") "/installation_id")))
"""
ANTHROPIC = """
(allow process-exec (literal "/usr/bin/security"))
(allow file-read* (subpath (string-append (param "OWNER") "/Library/Keychains")))
"""
OFFLINE = """
(deny network* (with no-report))
(deny file-read* (subpath "/Library/Keychains") (subpath "/System/Library/Keychains") (with no-report))
(deny mach-lookup (global-name "com.apple.securityd") (global-name "com.apple.securityd.xpc")
                  (global-name "com.apple.secd") (global-name "com.apple.secd.xpc"))
"""

# macOS authenticates signed builds, including different official packaging.
# Linux independently binds each version to the size and digest in linux_guard.
PRIVACY = ("cc-plugin-privacy",)
WITH_FLAGS = (*PRIVACY, "cc-plugin-flag-gate", "cc-plugin-flag")
MAC_CLAUDE = {
    "2.1.347 (Claude Code)": PRIVACY,
    "2.1.358 (Claude Code)": WITH_FLAGS,
}
CLAUDE_PLUGINS = {"darwin": MAC_CLAUDE, "linux": {**MAC_CLAUDE, "2.1.354 (Claude Code)": WITH_FLAGS}}
CLIENTS = {
    "openai": ("codex", "codex", "2DC432GLL2", ("codex-cli 0.177.4", "codex-cli 0.180.0")),
    "anthropic": ("claude", "com.anthropic.claude-code", "Q6L2SF6YDW", tuple(MAC_CLAUDE)),
}


def checked(cmd, options, stderr=subprocess.DEVNULL):
    return subprocess.run(cmd, **options, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=stderr, timeout=15, check=True).stdout


def command(guard, program):
    return ["/usr/bin/sandbox-exec", "-D", f"BIN={program}", *guard, str(program)]


def probe(guard, options, root):
    public = root / "tmp" / "probe"
    private = root / "private"
    public.write_bytes(b"public")
    private.write_bytes(b"private")
    cat = command(guard, "/bin/cat")
    require(checked([*cat, public], options) == b"public")
    denied = subprocess.run([*cat, private], **options, check=False, stdin=subprocess.DEVNULL,
                            capture_output=True, timeout=5)
    require(denied.returncode == 1 and not denied.stdout)


def claude_environment(env, scratch):
    env.update(CLAUDE_CODE_TMPDIR=str(scratch),
               CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1", CLAUDE_CODE_DISABLE_AUTO_MEMORY="1")


CLAUDE_FLAGS = ["--safe-mode", "--restricted", "--setting-sources", "", "--strict-mcp-config"]


def check_login(vendor, cmd, opts):
    if vendor == "openai":
        status = checked([*cmd, "login", "status"], opts, subprocess.STDOUT)
        require(status.splitlines()[-1:] == [b"Logged in using ChatGPT"])
    else:
        auth = json.loads(checked([*cmd, "auth", "status"], opts), object_pairs_hook=unique)
        require(auth["loggedIn"] is True and auth["authMethod"] == "claude.ai" and auth["apiProvider"] == "firstParty")


def check_empty(vendor, cmd, opts):
    args = ["login", "status"] if vendor == "openai" else ["auth", "status"]
    p = subprocess.run([*cmd, *args], **opts, stdin=subprocess.DEVNULL, capture_output=True, timeout=15, check=False)
    require(p.returncode == 1)
    if vendor == "openai":
        require(p.stderr.splitlines()[-1:] == [b"Not logged in"])
    else:
        auth = json.loads(p.stdout, object_pairs_hook=unique)
        require(auth["loggedIn"] is False and auth["authMethod"] == "none" and auth["apiProvider"] == "firstParty")


@contextmanager
def linux_client(vendor):
    from linux_guard import sandbox
    name = CLIENTS[vendor][0]
    login = (Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")) / "auth.json"
             if vendor == "openai" else Path.home() / ".claude" / ".credentials.json")
    with sandbox(name, login) as (build, version):
        cmd, opts = build(False)
        require(checked([*cmd, "--version"], opts).decode().strip() == version)
        cmd, opts = build(False)
        flags = []
        if vendor == "anthropic":
            claude_environment(opts["env"], "/tmp")
            flags = CLAUDE_FLAGS
        check_login(vendor, [*cmd, *flags], opts)
        cmd, opts = build(True)
        yield [*cmd, *flags], opts, version


def offline_check(vendor):
    require(sys.flags.isolated)
    if sys.platform == "darwin":
        with mac_client(vendor, offline=True) as (_, _, version):
            return version
    require(sys.platform == "linux")
    from linux_guard import sandbox
    name = CLIENTS[vendor][0]
    with sandbox(name, None) as (build, version):
        cmd, opts = build(False)
        require(checked([*cmd, "--version"], opts).decode().strip() == version)
        cmd, opts = build(False)
        if vendor == "anthropic":
            claude_environment(opts["env"], "/tmp")
            cmd.extend(CLAUDE_FLAGS)
        check_empty(vendor, cmd, opts)

    return version


def clean_terminal():
    require(sys.flags.isolated)
    require(not any(os.environ.get(k) for k in ("CODEX_THREAD_ID", "CLAUDECODE", "CI")))


def client(vendor):
    clean_terminal()
    if sys.platform == "linux":
        return linux_client(vendor)
    return mac_client(vendor, offline=False)


@contextmanager
def mac_client(vendor, *, offline):
    require(sys.platform == "darwin")
    name, identifier, team, versions = CLIENTS[vendor]
    binary = Path(shutil.which(name)).resolve(strict=True)
    with tempfile.TemporaryDirectory(dir="/tmp") as temp:
        root = Path(temp).resolve()
        work, scratch = root / "work", root / "tmp"
        work.mkdir(mode=0o500)
        scratch.mkdir(mode=0o700)
        env = {"PATH": "/usr/bin:/bin", "TMPDIR": str(scratch), "LANG": "en_US.UTF-8"}
        options = {"cwd": work, "env": env, "start_new_session": True}
        signature = f'anchor apple generic and identifier "{identifier}" and certificate leaf[subject.OU] = "{team}"'
        checked(["/usr/bin/codesign", "--verify", "-R=" + signature, binary], options)
        guard = ["-D", f"PROJECT={Path.cwd()}", "-D", f"WORK={work}", "-D", f"TMP={scratch}"]
        if offline:
            # No owner, login files, security executable or Keychain allowance.
            env.update(HOME=str(scratch), CODEX_HOME=str(scratch / ".codex"),
                       USER="fixture", LOGNAME="fixture", SHELL="/bin/zsh", DISABLE_AUTOUPDATER="1")
            (scratch / ".codex").mkdir(mode=0o700)
            guard.extend(["-p", POLICY + OFFLINE])
        elif vendor == "openai":
            profile = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")).resolve(strict=True)
            # The CLI opens this existing installation marker read/write. Refuse
            # creation, links or a changed marker, and never read its contents.
            marker = profile / "installation_id"
            before = marker.lstat()
            require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size == 36)
            env.update(HOME=str(scratch), CODEX_HOME=str(profile), CODEX_SQLITE_HOME=str(scratch),
                       XDG_CACHE_HOME=str(scratch), XDG_CONFIG_HOME=str(scratch))
            guard.extend(["-D", f"PROFILE={profile}", "-p", POLICY + OPENAI])
        else:
            env.update(HOME=str(Path.home()), USER=os.environ["USER"], LOGNAME=os.environ["LOGNAME"],
                       SHELL="/bin/zsh", DISABLE_AUTOUPDATER="1")
            guard.extend(["-D", f"OWNER={Path.home()}", "-p", POLICY + ANTHROPIC])
        if vendor == "anthropic":
            claude_environment(env, scratch)
        probe(guard, options, root)
        cmd = command(guard, binary)
        version = checked([*cmd, "--version"], options).decode().removesuffix("\n")
        require(version in versions)
        if vendor == "anthropic":
            cmd.extend(CLAUDE_FLAGS)
        if offline:
            check_empty(vendor, cmd, options)
        else:
            check_login(vendor, cmd, options)
        require(not any(work.iterdir()))
        yield cmd, options, version
        require(not any(work.iterdir()))
        if not offline and vendor == "openai":
            after = marker.lstat()
            require((before.st_ino, before.st_mtime_ns, before.st_size) ==
                    (after.st_ino, after.st_mtime_ns, after.st_size))
