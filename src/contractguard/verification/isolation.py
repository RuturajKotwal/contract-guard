"""Runtime assertions shared by the two Linux container entry points."""

import os
import socket
from pathlib import Path

UID = 65534
MEMORY_BYTES = 192 * 1024 * 1024
PIDS = 32
TMPFS_BYTES = 16 * 1024 * 1024
CPUS = 1


def check_runtime(*, readonly_channel: bool) -> None:
    proc = Path("/proc")
    cgroup = Path("/sys/fs/cgroup")
    status = dict(
        line.split(":", 1)
        for line in (proc / "self/status").read_text().splitlines()
        if ":" in line
    )
    active = {
        name
        for _, name in socket.if_nameindex()
        if int(Path("/sys/class/net", name, "flags").read_text(), 0) & 1
    }
    limit, period = (cgroup / "cpu.max").read_text().split()
    if not (
        os.geteuid() == UID
        and os.statvfs("/").f_flag & os.ST_RDONLY
        and os.statvfs("/payload").f_flag & os.ST_RDONLY
        and bool(os.statvfs("/channel").f_flag & os.ST_RDONLY) == readonly_channel
        and status["NoNewPrivs"].strip() == "1"
        and status["Seccomp"].strip() == "2"
        and int(status["CapEff"].strip(), 16) == 0
        and active == {"lo"}
        and len((proc / "net/route").read_text().splitlines()) == 1
        and not Path("/var/run/docker.sock").exists()
        and (cgroup / "memory.max").read_text().strip() == str(MEMORY_BYTES)
        and (cgroup / "memory.swap.max").read_text().strip() == "0"
        and (cgroup / "pids.max").read_text().strip() == str(PIDS)
        and limit.isdecimal()
        and int(limit) == CPUS * int(period)
    ):
        raise RuntimeError("The required container isolation controls were not observed")
