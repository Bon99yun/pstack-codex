"""Bound new admissions only. A missing resource probe always falls back to one slot."""
import math
import os
import subprocess
import sys

MIB = 1024**2


def capacity(limit, busy, cores, idle, free, pressure=None):
    if not (cores and cores > 0 and free >= 0 and math.isfinite(idle) and 0 <= idle <= 100):
        return 1, "unavailable"
    if pressure is not None and pressure != 1:
        return 1, "memory_pressure"
    # Leave 512 MiB of headroom and budget another 768 MiB per new CLI. A CPU
    # already occupied by our own task is not a second slot for a new process.
    memory = max(1, busy + (free - 512 * MIB) // (768 * MIB))
    cpu = min(max(1, cores * 4 // 5), max(1, busy + int(cores * idle / 100)))
    if idle < 12:
        cpu = 1
    slots = min(limit, memory, cpu)
    return slots, "plan" if slots == limit else "memory" if memory <= cpu else "cpu"


def sample(limit, busy):
    if limit == 1:
        return 1, "plan"
    try:
        import psutil
    except ImportError:
        return 1, "unavailable"
    try:
        cores = os.cpu_count()
        if hasattr(os, "sched_getaffinity"):
            cores = min(cores or 1, len(os.sched_getaffinity(0)))
        idle = psutil.cpu_times_percent(interval=0.1).idle
        free = psutil.virtual_memory().available
        pressure = None
        if sys.platform == "darwin":
            pressure = int(subprocess.check_output(
                ["/usr/sbin/sysctl", "-n", "kern.memorystatus_vm_pressure_level"],
                stderr=subprocess.DEVNULL, timeout=0.5))
        return capacity(limit, busy, cores, idle, free, pressure)
    except (OSError, AttributeError, TypeError, ValueError, NotImplementedError, psutil.Error,
            subprocess.SubprocessError):
        return 1, "unavailable"
