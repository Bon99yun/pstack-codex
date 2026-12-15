"""Fixed, dependency-free project adapters for the digest-approved bundle."""
import json
import os
import re
import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from pstack_contract import read_json, require, tomllib
from pstack_git import git, lines, safe_path

RUNNERS = {"npm": r"[a-z][a-z0-9_]{0,63}\.test\.mjs", "bun": r"[a-z][a-z0-9_]{0,63}\.test\.[jt]s",
           "cargo": r"[a-z][a-z0-9_]{0,63}\.rs"}


def project_copy(tree, dest):
    # Only input files from the verified checkout. No .git metadata, local tools,
    # environment files, package caches, links or ambient project configuration.
    names = lines(git(tree, "ls-files", "--cached", "--others", "-z"))
    require(len(names) <= 4096, "test fixture too large")
    size = 0
    dest.mkdir()
    for name in names:
        parts = name.casefold().split("/")
        require(not any(p in {"node_modules", ".cargo", "bunfig.toml", ".npmrc", ".bunfig.toml",
                              "rust-toolchain", "rust-toolchain.toml", "build.rs", "target"}
                        or p.startswith(".env") for p in parts), "unsupported runtime configuration")
        # Never traverse local Codex roles or skills. They are not test inputs.
        if any(p in {".agents", ".codex", ".gitmodules"} for p in parts):
            continue
        info = safe_path(tree, name)
        if info is None:
            continue  # deleted by the patch
        size += info.st_size
        require(size <= 64 * 1024 * 1024 and (tree / name).is_file(), "unsafe or oversized project")
        path = dest / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with os.fdopen(os.open(tree / name, os.O_RDONLY | os.O_NOFOLLOW), "rb") as src, path.open("xb") as dst:
            require(os.path.samestat(info, os.fstat(src.fileno())), "test file changed")
            shutil.copyfileobj(src, dst)


def tool(name, tree):
    found = shutil.which(name)
    require(found and os.path.isabs(found), f"prepared {name} required on PATH")
    path = Path(found).resolve(strict=True)
    require(path.is_file() and not path.is_relative_to(tree) and not path.is_relative_to(Path.cwd().resolve())
            and path.name != "rustup",
            "use a prepared external runtime, not a project tool or installer shim")
    return path


def prepare(tree, home, test, env):
    kind, name = test["runner"], test["file"]
    require(re.fullmatch(RUNNERS[kind], name), "invalid test basename")
    project = home / "project"
    project_copy(tree, project)
    scratch = home / "scratch"
    scratch.mkdir()
    env.update(HOME=str(scratch), TMPDIR=str(scratch), XDG_CACHE_HOME=str(scratch))
    selected = "tests/" + name
    require((project / selected).is_file(), "missing test in prepared project")
    binary = tool(kind, tree)
    roots = {binary.parent, project}
    if sys.platform == "linux":
        # The second sandbox stage re-enters Codex to install seccomp. Its
        # executable may be outside :minimal (e.g. a user-local installation).
        roots.add(tool("codex", tree))
    if kind == "cargo":
        manifest = tomllib.loads((project / "Cargo.toml").read_text())
        require(manifest.keys() == {"package"} and {"name", "version"} <= manifest["package"].keys()
                <= {"name", "version", "edition", "publish", "license", "description"}
                and (project / "Cargo.lock").is_file(), "require a simple locked Cargo package without dependencies")
        rustc = tool("rustc", tree)
        require(rustc.parent == binary.parent, "use the same prepared toolchain for rustc and cargo")
        roots.update([rustc.parent.parent, Path("/Library/Developer"), Path("/Applications/Xcode.app"),
                      Path("/opt/homebrew")])
        env.update(CARGO_HOME=str(scratch), CARGO_TARGET_DIR=str(scratch / "target"),
                   CARGO_NET_OFFLINE="true", RUSTC=str(rustc), CARGO_BUILD_JOBS="1", CARGO_TERM_COLOR="never")
        command = [binary, "test", "--frozen", "--offline", "--test", name[:-3], "--", "--format=pretty",
                   "--test-threads=1"]
    else:
        package = project / "package.json"
        original = read_json(package)
        require(isinstance(original, dict) and original.get("type", "module") in ("module", "commonjs")
                and not any(original.get(key) for key in ("workspaces", "dependencies", "devDependencies",
                                                          "optionalDependencies", "peerDependencies")),
                "require a prepared dependency-free package")
        # Rebuild the manifest. No original test command, lifecycle hooks or bin entries survive.
        clean = {"name": "pstack-check", "private": True, "type": original.get("type", "module")}
        if kind == "npm":
            node = tool("node", tree)
            roots.update([node.parent, binary.parent.parent])
            if sys.platform == "darwin":
                # The official Darwin build opens this platform file before it
                # starts npm. Never grant the enclosing system directory.
                openssl = Path("/System/Library/OpenSSL/openssl.cnf")
                if openssl.is_file() and openssl.resolve() == openssl:
                    roots.add(openssl)
            env.update(PATH=str(node.parent) + ":/usr/bin:/bin", npm_config_offline="true",
                       npm_config_ignore_scripts="true", npm_config_audit="false", npm_config_fund="false",
                       npm_config_update_notifier="false", npm_config_userconfig=os.devnull,
                       npm_config_cache=str(scratch / "cache"))
            # The shell line is constant. npm quotes the validated positional argument.
            clean["scripts"] = {"test": "node --test --test-isolation=none --test-reporter=tap"}
            command = [node, binary, "test", "--silent", "--offline", "--ignore-scripts", "--", selected]
        else:
            env.update(BUN_INSTALL_CACHE_DIR=str(scratch / "cache"), DO_NOT_TRACK="1")
            command = [binary, "--no-install", "--no-env-file", "test", "--reporter=junit",
                       "--reporter-outfile=" + str(scratch / "report.xml"), "./" + selected]
        package.write_text(json.dumps(clean))
    if any(path.is_relative_to("/opt/homebrew") for path in roots):
        roots.add(Path("/opt/homebrew"))
    rules = {str(p.resolve()): "read" for p in roots if p.exists()}
    require("/" not in rules, "unsafe runtime prefix")
    rules[":minimal"] = "read"
    rules[str(scratch)] = "write"
    profile = "[permissions.test.filesystem]\n" + "".join(
        f'{json.dumps(p)} = "{mode}"\n' for p, mode in rules.items())
    (home / "codex/config.toml").write_text(profile + "[permissions.test.network]\nenabled = false\n")
    return project, ["sandbox", "-P", "test", "--", *command]


def verdict(test, home, code, output):
    kind = test["runner"]
    failure = 101 if kind == "cargo" else 1
    message = "runner failed: incomplete, skipped, empty or inconsistent test report"
    require(code in (0, failure), "runner failed: tool or sandbox exit")
    require(len(output) < 4_000_000, "runner failed: oversized report")
    if kind == "npm":
        match = re.search(rb"(?m)^1\.\.(\d+)\n# tests (\d+)\n# suites 0\n# pass (\d+)\n# fail (\d+)\n"
                          rb"# cancelled 0\n# skipped (\d+)\n# todo 0\n# duration_ms [0-9.]+\s*\Z", output)
        require(match and output.startswith(b"TAP version 13\n"), "runner failed: no completed TAP report")
        # Node synthesizes a file-level TAP case for an empty module or
        # a load error, even with --test-isolation=none.
        name = re.escape(test["file"].encode())
        require(not re.search(rb"(?m)^# Subtest: (?:tests/)?" + name + rb"$", output),
                "runner failed: empty module or load failure")
        planned, total, passed, failed, skipped = map(int, match.groups())
        require(planned == total and len(re.findall(rb"(?m)^(?:not )?ok \d+ - ", output)) == total, message)
    elif kind == "cargo":
        match = re.search(rb"(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; "
                          rb"0 measured; 0 filtered out; finished in [0-9.]+s\s*\Z", output)
        require(match and (match[1] == b"ok") == (code == 0),
                "runner failed: compilation error or incomplete libtest report")
        passed, failed, skipped = map(int, match.groups()[1:])
        total = passed + failed + skipped
        require(re.findall(rb"(?m)^running (\d+) tests?$", output) == [str(total).encode()]
                and len(re.findall(rb"(?m)^test .+ \.\.\. (ok|FAILED|ignored).*$", output)) == total, message)
    else:
        path = home / "scratch/report.xml"
        info = safe_path(home, "scratch/report.xml")
        require(info and info.st_size < 4_000_000, "runner failed: missing or oversized Bun report")
        raw = path.read_bytes()
        require(b"<!" not in raw, message)
        try:
            root = ET.fromstring(raw)
            total, failed, skipped = (int(root.attrib[k]) for k in ("tests", "failures", "skipped"))
        except (ET.ParseError, KeyError, ValueError):
            require(False, message)
        cases = root.findall(".//testcase")
        require(root.tag == "testsuites" and len(cases) == total
                and all(c.get("file") == "tests/" + test["file"] for c in cases)
                and not root.findall(".//error") and len(root.findall(".//failure")) == failed
                and len(root.findall(".//skipped")) == skipped, message)
        passed = total - failed - skipped
    require(passed + failed > 0, "runner failed: empty or skipped suite")
    require(passed >= 0 and failed >= 0 and skipped >= 0
            and passed + failed + skipped == total and bool(code) == bool(failed), message)
    return 10 if failed else 0
