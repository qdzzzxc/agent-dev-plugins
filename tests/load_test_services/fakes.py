"""Подставные cgroup v2 и nvidia-smi для тестов без root, Docker и GPU."""

import os
import stat
from pathlib import Path

import pytest

MIB = 1024 * 1024

NVIDIA_SMI = """#!/bin/sh
# Подставной nvidia-smi: два вызова подряд дают растущую загрузку и память.
state="$(dirname "$0")/state"
n=$(cat "$state" 2>/dev/null || echo 0)
case "$*" in
  *mig.mode*) echo "0, NVIDIA A100-SXM4-40GB, 40960, 550.54.15, Disabled"; exit 0 ;;
  *query-gpu*)
    echo $((n + 1)) > "$state"
    echo "0, NVIDIA A100-SXM4-40GB, $((10 + n * 40)), $((1000 + n * 3000)), 40960, $((60 + n * 100)).5"
    exit 0 ;;
esac
echo "| NVIDIA-SMI 550.54.15   Driver Version: 550.54.15   CUDA Version: 12.4 |"
"""


def fake_cgroup(root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    files = {
        "cpu.stat": "usage_usec 1000000\nnr_periods 100\nnr_throttled 0\nthrottled_usec 0\n",
        "cpu.max": "100000 100000",
        "memory.max": str(1024 * MIB),
        "memory.current": str(50 * MIB),
        "memory.peak": str(200 * MIB),
        "memory.stat": f"anon {20 * MIB}\nfile {30 * MIB}\n",
        "memory.events": "low 0\nhigh 0\nmax 0\noom 0\noom_kill 0\n",
        "cgroup.threads": "1\n2\n3\n",
        "cgroup.procs": "1\n",
    }
    for name, text in files.items():
        (root / name).write_text(text)
    return root


def load(root: Path, *, usage_usec: int, memory_mib: int, anon_mib: int, threads: int) -> None:
    """Сервер «поработал»: растут CPU, память, потоки, есть троттлинг."""
    (root / "cpu.stat").write_text(
        f"usage_usec {usage_usec}\nnr_periods 200\nnr_throttled 50\nthrottled_usec 250000\n"
    )
    (root / "memory.current").write_text(str(memory_mib * MIB))
    (root / "memory.stat").write_text(f"anon {anon_mib * MIB}\nfile {30 * MIB}\n")
    (root / "cgroup.threads").write_text("\n".join(str(i) for i in range(threads)) + "\n")


def fake_nvidia_smi(bin_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    bin_dir.mkdir(parents=True, exist_ok=True)
    path = bin_dir / "nvidia-smi"
    path.write_text(NVIDIA_SMI)
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
