"""Замер ресурсов сервера во время ступени нагрузочного теста: cgroup v2, /proc и nvidia-smi.

Только стандартная библиотека Python 3.10+. Скопируй файл в проект и используй из генератора:

    target = Target.from_pid(1, cgroup_root="/host-cgroup")   # генератор в PID namespace сервера
    async with Monitor(target, gpu_ids=["0"]) as monitor:
        ...  # ступень нагрузки
    row["resources"] = monitor.result()

Или отдельно, без правки генератора (печатает JSON по Ctrl+C или через --duration):

    python resource_monitor.py --pid 1 --cgroup-root /host-cgroup --gpu-ids 0 --duration 30

CPU — в % одного ядра (100 = одно ядро). Память cgroup включает файловый кеш; `anon` — без него.
Пики по выборке (раз в `interval` с) могут быть ниже настоящих; `memory_peak_cgroup_mib` из
`memory.peak` точный, но считается с создания cgroup (контейнера), а не со старта ступени.
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import json
import shutil
import signal
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

MIB = 1024 * 1024
GPU_FIELDS = ("index", "name", "utilization.gpu", "memory.used", "memory.total", "power.draw")


def _read(path: Path) -> str | None:
    try:
        return path.read_text().strip()
    except (FileNotFoundError, PermissionError, OSError):
        return None


def _kv(path: Path) -> dict[str, int]:
    out: dict[str, int] = {}
    for line in (_read(path) or "").splitlines():
        key, _, value = line.partition(" ")
        if value.strip().lstrip("-").isdigit():
            out[key] = int(value)
    return out


@dataclass(frozen=True)
class Target:
    """Cgroup сервера и PID его главного процесса (для числа потоков, если cgroup не даёт)."""

    cgroup: Path
    pid: int | None = None

    @classmethod
    def from_pid(cls, pid: int, cgroup_root: str | Path = "/sys/fs/cgroup") -> Target:
        """Cgroup процесса `pid`; `cgroup_root` — куда смонтирован cgroup v2 хоста."""
        lines = (_read(Path(f"/proc/{pid}/cgroup")) or "").splitlines()
        relative = next((line[3:] for line in lines if line.startswith("0::")), None)
        if relative is None:
            raise RuntimeError("Нужен Linux с cgroup v2 (строка 0:: в /proc/<pid>/cgroup)")
        group = Path(cgroup_root) / relative.lstrip("/")
        if not (group / "cpu.stat").exists():
            raise RuntimeError(f"Нет {group}/cpu.stat: смонтируйте /sys/fs/cgroup хоста")
        return cls(group, pid)

    # --- одиночные чтения ---

    def cpu(self) -> dict[str, int]:
        return _kv(self.cgroup / "cpu.stat")

    def memory_mib(self) -> float:
        return int(_read(self.cgroup / "memory.current") or 0) / MIB

    def memory_stat(self) -> dict[str, int]:
        return _kv(self.cgroup / "memory.stat")

    def threads(self) -> int | None:
        tids = _read(self.cgroup / "cgroup.threads")
        if tids is not None:
            return len(tids.split())
        for line in (_read(Path(f"/proc/{self.pid}/status")) or "").splitlines():
            if line.startswith("Threads:"):
                return int(line.split()[1])
        return None

    def processes(self) -> int | None:
        procs = _read(self.cgroup / "cgroup.procs")
        return len(procs.split()) if procs is not None else None

    def limits(self) -> dict[str, Any]:
        """Лимиты cgroup: что реально выдано серверу в этом прогоне."""
        cpu_max = _read(self.cgroup / "cpu.max")
        quota, _, period = (cpu_max or "").partition(" ")
        memory_max = _read(self.cgroup / "memory.max")
        return {
            "cpu_max": cpu_max,
            "cpu_limit_cores": (
                round(int(quota) / int(period), 3) if quota.isdigit() and period.isdigit() else None
            ),
            "memory_max_mib": (
                round(int(memory_max) / MIB, 1) if memory_max and memory_max.isdigit() else None
            ),
        }


async def gpu_sample(gpu_ids: list[str] | None) -> list[dict[str, Any]]:
    """Одна выборка nvidia-smi; пустой список, если GPU или утилиты нет."""
    if shutil.which("nvidia-smi") is None:
        return []
    args = ["nvidia-smi", f"--query-gpu={','.join(GPU_FIELDS)}", "--format=csv,noheader,nounits"]
    if gpu_ids:
        args.append(f"--id={','.join(gpu_ids)}")
    process = await asyncio.create_subprocess_exec(
        *args, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL
    )
    stdout, _ = await process.communicate()
    if process.returncode != 0:
        return []
    rows = []
    for line in stdout.decode().splitlines():
        values = [value.strip() for value in line.split(",")]
        if len(values) != len(GPU_FIELDS):
            continue
        row: dict[str, Any] = dict(zip(GPU_FIELDS, values, strict=True))
        for key in GPU_FIELDS[2:]:
            try:
                row[key] = float(row[key])
            except ValueError:
                row[key] = None  # [N/A] у некоторых GPU
        rows.append(row)
    return rows


class Monitor:
    """Фоновая выборка ресурсов на время ступени."""

    def __init__(
        self, target: Target, interval: float = 0.5, gpu_ids: list[str] | None = None
    ) -> None:
        self.target = target
        self.interval = interval
        self.gpu_ids = gpu_ids
        self._stop = asyncio.Event()
        self._task: asyncio.Task[None] | None = None
        self._result: dict[str, Any] = {}

    async def __aenter__(self) -> Monitor:
        self._task = asyncio.create_task(self._run())
        return self

    async def __aexit__(self, *_: object) -> None:
        self._stop.set()
        if self._task is not None:
            await self._task

    def result(self) -> dict[str, Any]:
        return self._result

    async def _run(self) -> None:
        t = self.target
        start = previous = time.monotonic()
        first = last = t.cpu()
        memory_start = peak_memory = t.memory_mib()
        stat = t.memory_stat()
        anon_start = peak_anon = stat.get("anon", 0) / MIB
        peak_cpu = 0.0
        threads = [n for n in [t.threads()] if n is not None]
        processes = [n for n in [t.processes()] if n is not None]
        gpu: dict[str, dict[str, Any]] = {}
        samples = 0

        async def sample_gpu() -> None:
            for row in await gpu_sample(self.gpu_ids):
                item = gpu.setdefault(
                    str(row["index"]),
                    {
                        "name": row["name"],
                        "memory_total_mib": row["memory.total"],
                        "util": [],
                        "mem": [],
                        "power": [],
                    },
                )
                for key, field in (
                    ("util", "utilization.gpu"),
                    ("mem", "memory.used"),
                    ("power", "power.draw"),
                ):
                    if row[field] is not None:
                        item[key].append(row[field])

        await sample_gpu()
        while not self._stop.is_set():
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._stop.wait(), timeout=self.interval)
            now, cpu = time.monotonic(), t.cpu()
            if now > previous:
                usage = cpu.get("usage_usec", 0) - last.get("usage_usec", 0)
                peak_cpu = max(peak_cpu, usage / (now - previous) / 10_000)
            peak_memory = max(peak_memory, t.memory_mib())
            peak_anon = max(peak_anon, t.memory_stat().get("anon", 0) / MIB)
            if (n := t.threads()) is not None:
                threads.append(n)
            if (n := t.processes()) is not None:
                processes.append(n)
            await sample_gpu()
            previous, last = now, cpu
            samples += 1

        elapsed = max(previous - start, 1e-9)
        memory_peak_raw = _read(t.cgroup / "memory.peak")
        periods = last.get("nr_periods", 0) - first.get("nr_periods", 0)
        throttled = last.get("nr_throttled", 0) - first.get("nr_throttled", 0)
        self._result = {
            "interval_s": self.interval,
            "samples": samples,
            **t.limits(),
            "cpu_mean_pct_one_core": round(
                (last.get("usage_usec", 0) - first.get("usage_usec", 0)) / elapsed / 10_000, 1
            ),
            "cpu_peak_pct_one_core": round(peak_cpu, 1),
            "cpu_throttled_periods_pct": round(100 * throttled / periods, 1) if periods else 0.0,
            "cpu_throttled_s": round(
                (last.get("throttled_usec", 0) - first.get("throttled_usec", 0)) / 1e6, 2
            ),
            "memory_start_mib": round(memory_start, 1),
            "memory_peak_sampled_mib": round(peak_memory, 1),
            "memory_peak_cgroup_mib": (
                round(int(memory_peak_raw) / MIB, 1)
                if memory_peak_raw and memory_peak_raw.isdigit()
                else None
            ),
            "memory_anon_start_mib": round(anon_start, 1),
            "memory_anon_peak_sampled_mib": round(peak_anon, 1),
            "oom_kills": _kv(t.cgroup / "memory.events").get("oom_kill"),
            "threads_peak_sampled": max(threads) if threads else None,
            "processes_peak_sampled": max(processes) if processes else None,
            "gpu": {
                index: {
                    "name": item["name"],
                    "memory_total_mib": item["memory_total_mib"],
                    "util_mean_pct": round(sum(item["util"]) / len(item["util"]), 1)
                    if item["util"]
                    else None,
                    "util_peak_pct": max(item["util"], default=None),
                    "memory_used_start_mib": item["mem"][0] if item["mem"] else None,
                    "memory_used_peak_mib": max(item["mem"], default=None),
                    "power_peak_w": max(item["power"], default=None),
                }
                for index, item in gpu.items()
            },
        }


async def _main(args: argparse.Namespace) -> dict[str, Any]:
    target = Target.from_pid(args.pid, args.cgroup_root)
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop.set)
    async with Monitor(target, args.interval, args.gpu_ids) as monitor:
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(stop.wait(), timeout=args.duration)
    return monitor.result()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pid", type=int, required=True, help="PID процесса сервера")
    parser.add_argument("--cgroup-root", default="/sys/fs/cgroup", help="Где смонтирован cgroup v2")
    parser.add_argument("--interval", type=float, default=0.5, help="Период выборки, с")
    parser.add_argument("--gpu-ids", nargs="*", default=None, help="Индексы GPU для nvidia-smi")
    parser.add_argument("--duration", type=float, default=None, help="Секунды; без — до Ctrl+C")
    print(json.dumps(asyncio.run(_main(parser.parse_args())), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
