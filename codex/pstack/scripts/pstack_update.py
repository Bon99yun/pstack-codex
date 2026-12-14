"""Run the matching local converter from a private copy, never from an upstream checkout."""
import contextlib
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from pstack_contract import ROOT, digest, read_json, require


def update(args):
    checkout = args.checkout.resolve(strict=True)
    out = args.output.parent.resolve(strict=True) / args.output.name
    require(not out.is_relative_to(checkout) and not out.is_relative_to(ROOT) and not os.path.lexists(out),
            "choose a new output directory outside the checkout and plugin")
    require(not (args.offline and args.refresh_marketplace), "offline mode cannot refresh marketplace")
    inputs = read_json(ROOT / "scripts/update-inputs.json")
    with tempfile.TemporaryDirectory(prefix="pstack-update-") as directory:
        stage = Path(directory).resolve()
        for name, expected in inputs["tools"].items():
            file = checkout / "codex" / name
            require(file.resolve() == file and file.is_file() and file.stat().st_size <= 4_000_000,
                    "missing or redirected update input")
            raw = file.read_bytes()
            require(digest(raw) == expected, "converter does not match this release")
            (stage / name).parent.mkdir(exist_ok=True)
            (stage / name).write_bytes(raw)
        # No checkout imports, local Python bytecode or dynamic Git configuration.
        sys.path.insert(0, str(stage))
        try:
            import port
            import sources
            import sync
            port.DEST = ROOT
            sources.VENDOR = checkout / "pstack"
            sources.VENDOR_NAMES = inputs["vendor"]
            with contextlib.redirect_stdout(None):
                report = sync.refresh(out, offline=args.offline)
        finally:
            sys.path.pop(0)
    status = report["status"]
    ok = status in {"changed", "unchanged"}
    refreshed = False
    if args.refresh_marketplace and ok:
        subprocess.run(["codex", "plugin", "marketplace", "upgrade", "pstack-codex"],
                       check=True, capture_output=True, timeout=240)
        refreshed = True
    return {"source_status": status, "ok": ok, "marketplace_refreshed": refreshed, "output": str(out)}
