"""Systemlast: isolierte Kerne (Echtzeit), Kerne der Oberfläche, Arbeitsspeicher.

Quelle ist /proc (Linux). Die Kernlast ergibt sich aus der Differenz zweier Messungen von
/proc/stat. Isolierte Kerne stehen in /sys/devices/system/cpu/isolated (isolcpus=...).
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field


def parse_cpu_list(text: str) -> set[int]:
    """'1,3-5' -> {1, 3, 4, 5}"""
    out: set[int] = set()
    for part in (text or "").strip().split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            out.update(range(int(a), int(b) + 1))
        else:
            out.add(int(part))
    return out


def isolated_cpus(sys_path="/sys/devices/system/cpu/isolated", cmdline="/proc/cmdline") -> set[int]:
    try:
        cpus = parse_cpu_list(open(sys_path).read())
        if cpus:
            return cpus
    except (OSError, ValueError):
        pass
    try:  # Fallback: Kernel-Kommandozeile (isolcpus=domain,managed_irq,2-3)
        for tok in open(cmdline).read().split():
            if tok.startswith("isolcpus="):
                vals = [v for v in tok.split("=", 1)[1].split(",") if v and (v[0].isdigit())]
                return parse_cpu_list(",".join(vals))
    except (OSError, ValueError):
        pass
    return set()


def read_stat(path="/proc/stat") -> dict[int, tuple[int, int]]:
    """Je Kern (busy, total) in Jiffies."""
    out = {}
    try:
        for ln in open(path):
            if not ln.startswith("cpu") or ln.startswith("cpu "):
                continue
            f = ln.split()
            n = int(f[0][3:])
            v = [int(x) for x in f[1:]]
            idle = v[3] + (v[4] if len(v) > 4 else 0)  # idle + iowait
            total = sum(v[:8])  # ohne guest (in user enthalten)
            out[n] = (total - idle, total)
    except (OSError, ValueError, IndexError):
        pass
    return out


def read_mem(path="/proc/meminfo") -> tuple[float, float]:
    """(benutzt, gesamt) in Bytes."""
    vals = {}
    try:
        for ln in open(path):
            k, _, rest = ln.partition(":")
            if k in ("MemTotal", "MemAvailable"):
                vals[k] = int(rest.split()[0]) * 1024
    except (OSError, ValueError):
        pass
    total = vals.get("MemTotal", 0)
    return float(total - vals.get("MemAvailable", total)), float(total)


@dataclass
class Load:
    rt: float | None = None          # mittlere Last der isolierten Kerne in %, None = keine isolierten
    gui: float | None = None         # mittlere Last der Kerne, auf denen die Oberfläche laufen darf
    per_cpu: dict = field(default_factory=dict)
    rt_cpus: set = field(default_factory=set)
    gui_cpus: set = field(default_factory=set)
    mem_used: float = 0.0
    mem_total: float = 0.0

    @property
    def mem_pct(self) -> float:
        return 100.0 * self.mem_used / self.mem_total if self.mem_total else 0.0


class Sampler:
    def __init__(self, stat_path="/proc/stat", mem_path="/proc/meminfo", rt_cpus: set | None = None,
                 gui_cpus: set | None = None):
        self.stat_path, self.mem_path = stat_path, mem_path
        self.rt_cpus = isolated_cpus() if rt_cpus is None else set(rt_cpus)
        if gui_cpus is None:
            try:
                gui_cpus = set(os.sched_getaffinity(0))
            except (AttributeError, OSError):
                gui_cpus = set()
        self.gui_cpus = set(gui_cpus) - self.rt_cpus
        self._last = read_stat(stat_path)

    def sample(self) -> Load:
        now = read_stat(self.stat_path)
        per = {}
        for n, (b, t) in now.items():
            b0, t0 = self._last.get(n, (b, t))
            dt = t - t0
            per[n] = max(0.0, min(100.0, 100.0 * (b - b0) / dt)) if dt > 0 else 0.0
        self._last = now
        gui = self.gui_cpus or (set(per) - self.rt_cpus)

        def avg(cpus):
            vals = [per[c] for c in cpus if c in per]
            return sum(vals) / len(vals) if vals else None

        used, total = read_mem(self.mem_path)
        return Load(rt=avg(self.rt_cpus) if self.rt_cpus else None, gui=avg(gui), per_cpu=per,
                    rt_cpus=set(self.rt_cpus), gui_cpus=set(gui), mem_used=used, mem_total=total)
