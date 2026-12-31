"""Rebuild the Codex distribution from the tracked pstack tree and native files."""
import argparse
import hashlib
import json
import re
from pathlib import Path

import guidance
import sources

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "pstack"
DEST = HERE / "pstack"
POLICY = "policy:\n  allow_implicit_invocation: false\n"
DISCOVERABLE = POLICY.replace("false", "true")
RULE = guidance.RULE
EXTRA_SKILLS = {"deslop": "deslop.md"}
DESLOP = "cursor-team-kit/skills/deslop/SKILL.md"
BRIEFS = {
    "agents/poteto-agent.md": "skills/poteto-mode/references/poteto-agent.md",
    "agents/comment-sicko.md": "skills/no-comments/references/comment-sicko.md",
}

# Only host code, role templates and the native protocol are maintained in place.
NATIVE = {
    "CODEX.md", ".codex-plugin/plugin.json", "scripts/pstack_codex.py",
    "skills/arena/scripts/ballot.py", "skills/arena/scripts/isolate.py", "skills/arena/scripts/judge.py",
    "skills/arena/scripts/linux_guard.py", "skills/arena/scripts/landlock.c",
    "skills/deslop/scripts/candidate.py", "skills/deslop/scripts/expect_failure.py",
    "skills/poteto-mode/scripts/worktree-audit.sh",
    "skills/poteto-mode/scripts/watch-pr/watch-pr", "skills/poteto-mode/scripts/watch-pr/start.ts",
    "skills/show-me-your-work/scripts/log.sh",
}
NATIVE.update(f"agents/pstack-{role}.toml" for role in
              ("explorer", "implementer", "reviewer", "verifier", "writer", "experimenter", "comment-sicko"))
NATIVE.update(f"scripts/pstack_{module}.py" for module in
              ("agents", "capacity", "cli", "contract", "flow", "git", "guard", "integration", "jobs", "migration", "protocol", "rpc", "runners", "trace", "update", "usage"))
NATIVE.update({"RUNS.md", "examples/inspect.json", "examples/edit.json", "examples/pipeline.json", "schemas/result.json", "scripts/locate.py"})

def header_and_body(text):
    if not text.startswith("---\n") or "\n---\n" not in text:
        raise ValueError("expected skill frontmatter")
    return text[4:].split("\n---\n", 1)


def policy(name, header):
    keys = re.findall(r"^disable-model-invocation: (.*)$", header, re.MULTILINE)
    if keys not in ([], ["true"], ["false"]):
        raise ValueError("review invocation policy: " + name)
    interface = ""
    if name == "poteto-mode" and "icon: crown\ncolor: yellow" in header:
        interface = 'interface:\n  display_name: "👑 Poteto mode"\n  brand_color: "#FFFF00"\n'
    return interface + (POLICY if keys == ["true"] else DISCOVERABLE)


def skill(path, text, names):
    name = path.parent.name
    header, body = header_and_body(text)
    if not header.startswith(f"name: {name}\ndescription: "):
        raise ValueError(f"review name and description: {path}")
    header = re.sub(r"^disable-model-invocation: (?:true|false)\n?", "", header, flags=re.MULTILINE).rstrip()
    header = guidance.calls(header, names)
    header = header.replace("via create-skill + unslop", "via skill-creator + unslop")
    if name == "setup-pstack":
        header = header.replace("writes an always-applied rule", "offers a project rule")
    scope = RULE if name == "deslop" else RULE + "\n\n" + guidance.COMMIT
    body = guidance.adapt(path, body.strip(), names)
    if name == "deslop":
        body += "\n" + (HERE / EXTRA_SKILLS[name]).read_text()
    return f"---\n{header}\n---\n\n{scope}\n\n{body}"


def convert(path, text, names):
    name = path.parts[1]
    if path.name == "SKILL.md":
        return skill(path, text, names)
    if path.suffix == ".md":
        return guidance.adapt(path, text, names)
    if path.name == "run.ts" and name == "statechart":
        if path.parent.name == "lean":
            return text.replace("if (where.status !== 0 && !where.error)", 'if (where.status !== 0 && !where.error && process.env.PSTACK_ALLOW_INSTALL === "1")')
        return text.replace('    const r = await mise("install"', '''    if (process.env.PSTACK_ALLOW_INSTALL !== "1") {
      throw new Error("Set TLA2TOOLS and JAVA or explicitly authorize mise provisioning with PSTACK_ALLOW_INSTALL=1.");
    }
    const r = await mise("install"''')
    if path.name == "package.json":
        package = json.loads(text)
        package.pop("scripts", None)  # Tests run from the upstream tree in a scratch copy.
        text = json.dumps(package, indent=2) + "\n"
    return text.replace("@cursor-skill/", "@pstack-codex/")


def build(output, check=False, records=None, lock=None):
    records = sources.inputs(lock) if records is None else records
    files = sorted(Path(p) for p in records if p == "LICENSE" or p.startswith("skills/"))
    names = sorted([p.parent.name for p in files if p.name == "SKILL.md"] + list(EXTRA_SKILLS))
    if any(len(p.parts) >= 2 and p.parts[1].lower() in EXTRA_SKILLS for p in files):
        raise ValueError("source overlaps a Codex-only skill path")
    expected = set()
    projected = {str(p) for p in files} | {p for p in NATIVE if p.startswith("skills/")}
    projected.update(f"skills/{name}/SKILL.md" for name in EXTRA_SKILLS)
    if projected.intersection(BRIEFS.values()):
        raise ValueError("source overlaps an adapted agent brief")
    sources.validate(projected | set(BRIEFS.values()) | {"skills/deslop/LICENSE"} |
                     {f"skills/{name}/agents/openai.yaml" for name in names})

    def emit(path, data, executable=False):
        target = output / path
        expected.add(path)
        if check:
            if (not target.is_file() or target.read_bytes() != data
                    or bool(target.stat().st_mode & 0o111) != executable):
                raise ValueError(f"Regenerate {path}")
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            target.chmod(0o755 if executable else 0o644)

    tools = ("sync.py", "compat.json", "sources.py", "sources.json", "verify.py", "port.py", "guidance.py", "fixtures/skills.tsv",
             *EXTRA_SKILLS.values())
    checks = {name: hashlib.sha256((HERE / name).read_bytes()).hexdigest() for name in tools}
    if lock is not None:
        # The candidate must also reproduce after its lock is adopted.
        checks["sources.json"] = hashlib.sha256((json.dumps(lock, indent=2, ensure_ascii=False) + "\n").encode()).hexdigest()
    manifest = {"tools": checks, "vendor": sorted(sources.vendor())}
    emit(Path("scripts/update-inputs.json"), (json.dumps(manifest, indent=2) + "\n").encode())
    for src, dest in BRIEFS.items():
        _, body = header_and_body(records[src][0])
        emit(Path(dest), guidance.adapt(Path(dest), body.strip(), names).encode())
    emit(Path("skills/deslop/LICENSE"), records["cursor-team-kit/LICENSE"][0].encode())
    # Keep the Team Kit source separate so a pstack or mirror path cannot shadow it.
    files.append(Path("skills/deslop/SKILL.md"))
    for native in sorted(NATIVE):
        source = DEST / native
        if not source.is_file():
            raise ValueError(f"Missing native file: {native}")
        if output != DEST or check:
            emit(Path(native), source.read_bytes(), source.name in ("watch-pr", "worktree-audit.sh", "log.sh"))
        else:
            expected.add(Path(native))
    for path in files:
        if (str(path) in NATIVE or "test" in path.parts[2:] or ".test" in path.name
                or path.name in {"bootstrap.ts", "types.compile.ts", "tsconfig.json"}):
            continue
        if path.name == "openai.yaml":
            if path.parent.name != "agents" or len(path.parts) != 4 or path.parts[1] not in names:
                raise ValueError(f"unexpected policy: {path}")
            raise ValueError(f"review new source policy before translating it: {path}")
        text, executable = records[DESLOP if str(path) == "skills/deslop/SKILL.md" else str(path)]
        if path.name == "SKILL.md":
            emit(path.parent / "agents/openai.yaml", policy(path.parent.name, header_and_body(text)[0]).encode())
        if path.name != "LICENSE":
            text = convert(path, text, names)
        emit(path, text.encode(), executable)
    extras = {p.relative_to(output) for p in output.rglob("*") if p.is_file()} - expected
    if extras:
        raise ValueError(f"Review unexpected plugin files: {sorted(extras)[:5]}")
    print(f"{len(names) - len(EXTRA_SKILLS)} pstack + {len(EXTRA_SKILLS)} Team Kit skills, {len(expected)} files")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--output", type=Path, default=DEST)
    args = parser.parse_args()
    output = args.output.resolve()
    if output != DEST and output.exists() and any(output.iterdir()):
        parser.error("use an empty output directory")
    build(output, args.check)
