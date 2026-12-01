"""Паспорт окружения нагрузочного теста: CPU, RAM, GPU/VRAM, ОС, Docker и образ.

Только стандартная библиотека Python 3.10+. Запускай на хосте, где идёт тест (не в
контейнере генератора: там не видно Docker), и клади вывод в отчёт как есть:

    python collect_env.py --image my-service:loadtest --out reports/env.json

Чего нет на машине, то выводится как null — это тоже факт для отчёта («GPU нет»).
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

MIB = 1024 * 1024


def _run(*args: str) -> str | None:
    if shutil.which(args[0]) is None:
        return None
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=20, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return result.stdout.strip() if result.returncode == 0 else None


def cpu() -> dict[str, Any]:
    info: dict[str, str] = {}
    for line in (_run("lscpu") or "").splitlines():
        key, _, value = line.partition(":")
        info[key.strip()] = value.strip()
    model = info.get("Model name")
    if model is None:
        cpuinfo = Path("/proc/cpuinfo")
        lines = cpuinfo.read_text().splitlines() if cpuinfo.exists() else []
        model = next(
            (ln.split(":", 1)[1].strip() for ln in lines if ln.startswith("model name")), None
        )
    physical = None
    if info.get("Core(s) per socket", "").isdigit() and info.get("Socket(s)", "").isdigit():
        physical = int(info["Core(s) per socket"]) * int(info["Socket(s)"])
    return {
        "model": model,
        "logical_cpus": os.cpu_count(),
        "physical_cores": physical,
        "threads_per_core": int(info["Thread(s) per core"])
        if info.get("Thread(s) per core", "").isdigit()
        else None,
        "max_mhz": info.get("CPU max MHz"),
        "architecture": platform.machine(),
    }


def memory() -> dict[str, Any]:
    values: dict[str, int] = {}
    meminfo = Path("/proc/meminfo")
    for line in meminfo.read_text().splitlines() if meminfo.exists() else []:
        key, _, rest = line.partition(":")
        number = rest.split()
        if number and number[0].isdigit():
            values[key] = int(number[0]) * 1024
    return {
        "total_mib": round(values["MemTotal"] / MIB) if "MemTotal" in values else None,
        "available_mib": round(values["MemAvailable"] / MIB) if "MemAvailable" in values else None,
        "swap_total_mib": round(values["SwapTotal"] / MIB) if "SwapTotal" in values else None,
    }


def gpus() -> dict[str, Any]:
    query = _run(
        "nvidia-smi",
        "--query-gpu=index,name,memory.total,driver_version,mig.mode.current",
        "--format=csv,noheader,nounits",
    )
    if query is None:
        return {"present": False, "devices": [], "cuda_version": None}
    devices = []
    for line in query.splitlines():
        parts = [part.strip() for part in line.split(",")]
        if len(parts) >= 4:
            devices.append(
                {
                    "index": parts[0],
                    "name": parts[1],
                    "memory_total_mib": float(parts[2])
                    if parts[2].replace(".", "").isdigit()
                    else None,
                    "driver": parts[3],
                    "mig_mode": parts[4] if len(parts) > 4 else None,
                }
            )
    header = _run("nvidia-smi") or ""
    cuda = None
    if "CUDA Version:" in header:
        cuda = header.split("CUDA Version:", 1)[1].split()[0].strip("|")
    return {"present": bool(devices), "devices": devices, "cuda_version": cuda}


def system() -> dict[str, Any]:
    pretty = None
    release = Path("/etc/os-release")
    for line in release.read_text().splitlines() if release.exists() else []:
        if line.startswith("PRETTY_NAME="):
            pretty = line.split("=", 1)[1].strip('"')
    return {
        "os": pretty,
        "kernel": platform.release(),
        "cgroup_v2": Path("/sys/fs/cgroup/cgroup.controllers").exists(),
        "python": platform.python_version(),
    }


def docker(image: str | None) -> dict[str, Any]:
    out: dict[str, Any] = {
        "server_version": _run("docker", "version", "--format", "{{.Server.Version}}"),
        "compose_version": _run("docker", "compose", "version", "--short"),
    }
    if image:
        size = _run("docker", "image", "inspect", "--format", "{{.Size}}", image)
        out["image"] = image
        out["image_size_mib"] = round(int(size) / MIB, 1) if size and size.isdigit() else None
        out["image_id"] = _run("docker", "image", "inspect", "--format", "{{.Id}}", image)
    return out


def collect(image: str | None = None) -> dict[str, Any]:
    return {
        "collected_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "host": platform.node(),
        "cpu": cpu(),
        "memory": memory(),
        "gpu": gpus(),
        "system": system(),
        "docker": docker(image),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--image", default=None, help="Образ сервиса: размер и id для отчёта")
    parser.add_argument("--out", type=Path, default=None, help="Куда записать JSON")
    args = parser.parse_args()
    text = json.dumps(collect(args.image), ensure_ascii=False, indent=2)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
