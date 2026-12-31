"""Ubuntu x86-64 namespace policy for the two pinned native arena clients."""
import hashlib
import os
import platform
import shutil
import stat
import struct
import subprocess
import tempfile
from contextlib import ExitStack, contextmanager
from pathlib import Path

from ballot import require

# Bind all three attributes to the same verified distribution.
RELEASES = {
    "codex": {
        300694200: ("3a06dba71debee8e224a2456767df20081b94478eae5341af05a8ba5f132885f", "codex-cli 0.177.4"),
        313966136: ("edfc602904a8b44824d8741ee1c38574ba880734157e17181de72aa56deac316", "codex-cli 0.179.0"),
        317412152: ("046cfe6da4cb02263537141873d63f8a7b457062aabc4a47d99a08c37ccec51b", "codex-cli 0.180.0"),
    },
    "claude": {
        313025280: ("4e4eea994ca6eb684ac161b897e1871aa286d900b57cd7a0a813c96cdc394fb9", "2.1.347 (Claude Code)"),
        326361776: ("90de4f327e39b750d9592f5c5254b398f43b5dbc6faa91dc688b7006966ed7e5", "2.1.354 (Claude Code)"),
        326460080: ("b4867406bbf4053e627d466a46dde08b509962e4f0cd240deefc08ed440617d5", "2.1.358 (Claude Code)"),
    },
}
LIBS = ("libc.so.6", "libpthread.so.0", "libdl.so.2", "libm.so.6", "librt.so.1")


def pinned_binary(name, root, stack):
    # Snapshot into a private directory; hash and mount that open inode.
    # PATH and changes to the original installation cannot change our client.
    target = root / name
    path = shutil.which(name)
    require(path is not None)
    # A PATH candidate can be a special file. Never block on a FIFO or copy
    # unbounded data from a device or a growing file into the private snapshot.
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as src, target.open("xb") as dst:
        info = os.fstat(fd)
        size = info.st_size
        require(stat.S_ISREG(info.st_mode) and size in RELEASES[name])
        expected, version = RELEASES[name][size]
        remaining = size
        while remaining:
            block = src.read(min(1 << 20, remaining))
            require(block)
            dst.write(block)
            remaining -= len(block)
        require(not src.read(1))
    target.chmod(0o500)
    binary = stack.enter_context(target.open("rb"))
    digest = hashlib.sha256()
    for chunk in iter(lambda: binary.read(1 << 20), b""):
        digest.update(chunk)
    require(digest.hexdigest() == expected)
    return binary.fileno(), version


def syscall_filter():
    # Classic BPF for seccomp_data on x86-64. Reject compat ABIs, executable
    # anonymous files, io_uring and host socket families other than IP.
    deny, allow = 0x00050001, 0x7fff0000  # ERRNO(EPERM), ALLOW
    code = [(0x20, 0, 0, 4), (0x15, 1, 0, 0xc000003e), (6, 0, 0, deny),
            (0x20, 0, 0, 0), (0x35, 0, 1, 0x40000000), (6, 0, 0, deny)]
    for number in (319, 322, 425):  # memfd_create, execveat, io_uring_setup
        code.extend([(0x15, 0, 1, number), (6, 0, 0, deny)])
    code.extend([(0x15, 0, 4, 41), (0x20, 0, 0, 16), (0x15, 2, 0, 2),
                 (0x15, 1, 0, 10), (6, 0, 0, deny), (6, 0, 0, allow)])
    return b"".join(struct.pack("HBBI", *ins) for ins in code)


def mounts(work, scratch, guard):
    args = ["/usr/bin/bwrap", "--unshare-all", "--unshare-user", "--disable-userns",
            "--cap-drop", "ALL", "--die-with-parent", "--hostname", "arena",
            "--as-pid-1", "--proc", "/proc", "--remount-ro", "/proc",
            "--ro-bind", str(guard), "/guard", "--bind", str(scratch), "/tmp",
            "--dir", str(work), "--chdir", str(work)]
    for node in ("null", "zero", "random", "urandom"):
        args.extend(["--dev-bind", "/dev/" + node, "/dev/" + node])
    for path in ("/lib64/ld-linux-x86-64.so.2", *("/lib/x86_64-linux-gnu/" + lib for lib in LIBS),
                 "/etc/resolv.conf", "/etc/ssl/certs/ca-certificates.crt"):
        args.extend(["--ro-bind", str(Path(path).resolve(strict=True)), path])
    return args


def probe(base, options, root, scratch):
    public = scratch / "probe-public"
    private = root / "probe-private"
    private.write_bytes(b"hidden")
    public.write_bytes(b"visible")
    guard = [*base, "--ro-bind", "/usr/bin/cat", "/probe", "--remount-ro", "/", "--", "/guard"]

    def run(*cmd):
        return subprocess.run([*guard, *cmd], **options, capture_output=True, check=False,
                              stdin=subprocess.DEVNULL, timeout=5)

    read = run("/probe", "/tmp/probe-public")
    require(read.returncode == 0 and read.stdout == b"visible")
    for hidden in (str(private), "/proc/self/mountinfo", "/proc/1/environ"):
        denied = run("/probe", hidden)
        require(denied.returncode == 1 and not denied.stdout)
    require(run("/bin/sh", "-c", "exit 0").returncode != 0)
    scratch_tool = scratch / "probe-tool"
    shutil.copy2("/usr/bin/true", scratch_tool)
    require(run("/tmp/probe-tool").returncode != 0)
    public.unlink()
    scratch_tool.unlink()


@contextmanager
def sandbox(name, login):
    require(platform.machine() == "x86_64" and os.getuid() != 0)
    with ExitStack() as stack:
        root = Path(stack.enter_context(tempfile.TemporaryDirectory(dir="/var/tmp")))
        scratch = Path(stack.enter_context(tempfile.TemporaryDirectory(dir="/run/lock")))
        require(os.statvfs(scratch).f_flag & os.ST_NOEXEC)
        work = root / "work"
        work.mkdir(mode=0o500)
        home = Path("/tmp/home")
        (scratch / "home" / ".codex").mkdir(parents=True)
        (scratch / "home" / ".claude").mkdir()
        env = {"PATH": "/bin", "LANG": "C.UTF-8", "HOME": str(home), "TMPDIR": "/tmp",
               "CODEX_HOME": str(home / ".codex"), "DISABLE_AUTOUPDATER": "1"}
        options = {"cwd": work, "start_new_session": True, "env": env}
        guard = root / "guard"
        subprocess.run(["/usr/bin/cc", "-O2", "-Wall", "-Werror", str(Path(__file__).with_name("landlock.c")),
                        "-o", guard], env={"PATH": "/usr/bin:/bin", "TMPDIR": str(root)}, cwd=root,
                       stdin=subprocess.DEVNULL, check=True, timeout=15)
        base = mounts(work, scratch, guard)
        probe(base, options, root, scratch)
        binary, version = pinned_binary(name, root, stack)
        inner = "/bin/" + name
        base.extend(["--ro-bind-fd", str(binary), inner])
        descriptors = [binary]
        if login is not None:
            fd = os.open(login, os.O_PATH | os.O_NOFOLLOW)
            stack.callback(os.close, fd)
            info = os.fstat(fd)
            require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid() and info.st_nlink == 1)
            dest = home / (".codex" if name == "codex" else ".claude") / login.name
            base.extend(["--ro-bind-fd", str(fd), str(dest)])
            descriptors.append(fd)
        policy = syscall_filter()

        def invocation(network):
            program = stack.enter_context(tempfile.TemporaryFile())
            program.write(policy)
            program.seek(0)
            cmd = [*base, *(["--share-net"] if network else []), "--seccomp", str(program.fileno()),
                   "--remount-ro", "/", "--", "/guard", inner]
            return cmd, dict(options, pass_fds=(*descriptors, program.fileno()))
        yield invocation, version
        require(not any(work.iterdir()))
