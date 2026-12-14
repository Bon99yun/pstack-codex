"""Own one CLI process group even if the controlling pstack process dies."""

import os
import select
import signal
import subprocess
import sys
import time

import psutil


def signal_group(group, sig):
    try:
        os.killpg(group, sig)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        # Darwin can return EPERM during exit. Keep checking until the group is gone.
        return True


def descendants(process):
    try:
        return set(process.children(recursive=True))
    except psutil.NoSuchProcess:
        return set()


def running(process):
    try:
        return process.is_running() and process.status() != psutil.STATUS_ZOMBIE
    except psutil.NoSuchProcess:
        return False
    except psutil.AccessDenied:
        return True


def supervise(lifetime, command, test=False):
    # The parent alone owns the write end. EOF also covers an uncatchable SIGKILL.
    child = subprocess.Popen(command, start_new_session=True)
    os.close(0)
    os.close(1)
    # Some shell tools create a separate PTY session. Keep identity-checked handles
    # to observed descendants so exiting their immediate parent cannot hide them.
    seen = set()
    uncertain = False
    try:
        owner = psutil.Process(child.pid)
        while child.poll() is None:
            seen = {p for p in seen if running(p)} | descendants(owner)
            if select.select([lifetime], [], [], 0.25)[0]:
                seen.update(descendants(owner))
                break
    except psutil.NoSuchProcess:
        child.poll()
    except (psutil.Error, OSError, ValueError):
        uncertain = True  # still terminate the group before surfacing the failure
    for sig, grace in ((signal.SIGTERM, 0.8), (signal.SIGKILL, 2)):
        signal_group(child.pid, sig)
        for process in seen:
            try:
                process.send_signal(sig)
            except psutil.NoSuchProcess:
                pass
            except psutil.AccessDenied:
                uncertain = True
        end = time.monotonic() + grace
        while time.monotonic() < end:
            child.poll()
            if not signal_group(child.pid, 0) and not any(map(running, seen)):
                if test == "runtime" and not uncertain and child.returncode in (0, 1, 101):
                    return 20 + child.returncode  # keep guard failure distinct from test failure
                if test == "python" and not uncertain and child.returncode in (0, 10, 11):
                    return child.returncode
                return 1 if uncertain else (12 if test else 0)
            time.sleep(0.025)
    return 1


if __name__ == "__main__":
    test = {"--test": "python", "--runtime": "runtime"}.get(sys.argv[2])
    sys.exit(supervise(int(sys.argv[1]), sys.argv[3:] if test else sys.argv[2:], test))
