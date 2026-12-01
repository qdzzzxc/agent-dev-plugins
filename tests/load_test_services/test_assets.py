"""Монитор ресурсов, паспорт окружения и шаблон генератора — без Docker, root и GPU."""

import asyncio
import json
import os
import shutil
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import collect_env
import pytest
from fakes import fake_cgroup, fake_nvidia_smi, load
from resource_monitor import Monitor, Target

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "plugins" / "python-service" / "skills" / "load-test-services"


@pytest.fixture
def no_gpu(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    empty = tmp_path / "empty-bin"
    empty.mkdir()
    monkeypatch.setenv("PATH", f"{empty}{os.pathsep}/usr/bin:/bin")
    monkeypatch.setattr(
        shutil, "which", lambda name, *a, **k: None if name == "nvidia-smi" else "/bin/" + name
    )


def test_monitor_reports_cpu_memory_threads_and_gpu(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    group = fake_cgroup(tmp_path / "cg")
    fake_nvidia_smi(tmp_path / "bin", monkeypatch)

    async def run() -> dict:
        async with Monitor(Target(group), interval=0.05) as monitor:
            await asyncio.sleep(0.12)
            load(group, usage_usec=1_500_000, memory_mib=180, anon_mib=120, threads=40)
            await asyncio.sleep(0.12)
        return monitor.result()

    result = asyncio.run(run())
    assert result["cpu_limit_cores"] == 1.0 and result["memory_max_mib"] == 1024.0
    assert result["cpu_mean_pct_one_core"] > 0 and result["cpu_peak_pct_one_core"] > 0
    assert result["cpu_throttled_periods_pct"] == 50.0 and result["cpu_throttled_s"] == 0.25
    assert result["memory_start_mib"] == 50.0 and result["memory_peak_sampled_mib"] == 180.0
    assert result["memory_peak_cgroup_mib"] == 200.0
    assert (
        result["memory_anon_start_mib"] == 20.0 and result["memory_anon_peak_sampled_mib"] == 120.0
    )
    assert result["oom_kills"] == 0 and result["threads_peak_sampled"] == 40
    gpu = result["gpu"]["0"]
    assert gpu["name"] == "NVIDIA A100-SXM4-40GB" and gpu["memory_total_mib"] == 40960.0
    assert gpu["memory_used_start_mib"] == 1000.0
    assert gpu["memory_used_peak_mib"] > gpu["memory_used_start_mib"]
    assert gpu["util_peak_pct"] >= gpu["util_mean_pct"] > 0
    assert gpu["power_peak_w"] > 60


def test_monitor_without_gpu_and_from_real_pid(no_gpu: None) -> None:
    async def run() -> dict:
        target = Target.from_pid(os.getpid())
        async with Monitor(target, interval=0.05) as monitor:
            await asyncio.sleep(0.1)
        return monitor.result()

    result = asyncio.run(run())
    assert result["gpu"] == {}
    assert result["threads_peak_sampled"] and result["memory_start_mib"] > 0


def test_from_pid_explains_missing_cgroup(tmp_path: Path) -> None:
    with pytest.raises(RuntimeError, match="cpu.stat"):
        Target.from_pid(os.getpid(), cgroup_root=tmp_path)


def test_collect_env_with_and_without_gpu(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    env = collect_env.collect()
    assert env["cpu"]["logical_cpus"] and env["memory"]["total_mib"]
    assert env["system"]["kernel"]
    fake_nvidia_smi(tmp_path / "bin", monkeypatch)
    gpu = collect_env.gpus()
    assert gpu["present"] and gpu["cuda_version"] == "12.4"
    assert gpu["devices"][0] == {
        "index": "0",
        "name": "NVIDIA A100-SXM4-40GB",
        "memory_total_mib": 40960.0,
        "driver": "550.54.15",
        "mig_mode": "Disabled",
    }


def test_monitor_cli_prints_json(tmp_path: Path) -> None:
    out = subprocess.run(
        [
            sys.executable,
            "-I",
            str(SKILL / "assets" / "resource_monitor.py"),
            "--pid",
            str(os.getpid()),
            "--duration",
            "0.3",
            "--interval",
            "0.1",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "cpu_mean_pct_one_core" in json.loads(out.stdout)


class _Service(BaseHTTPRequestHandler):
    """Минимальный сервис под сценарии шаблона: health, status, items."""

    busy = 1  # первый POST /items получает 409 — проверка очереди

    def log_message(self, *_: object) -> None:
        pass

    def _send(self, code: int, body: dict, headers: dict | None = None) -> None:
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        self._send(200, {"ok": True})

    def do_POST(self) -> None:
        if _Service.busy:
            _Service.busy -= 1
            self._send(409, {"retry_after": 0.05}, {"Retry-After": "0.05"})
        else:
            self._send(201, {"id": 1})


def test_template_runs_end_to_end(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Шаблон, скопированный как в проект, проходит две ступени и пишет полный отчёт."""
    project = tmp_path / "project"
    (project / "scripts").mkdir(parents=True)
    shutil.copy(SKILL / "assets" / "load_test_template.py", project / "scripts" / "load_test.py")
    shutil.copy(
        SKILL / "assets" / "resource_monitor.py", project / "scripts" / "resource_monitor.py"
    )
    (project / "scripts" / "__init__.py").write_text("")
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Service)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    out = project / "report.json"
    try:
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "scripts.load_test",
                "--base-url",
                f"http://127.0.0.1:{server.server_port}",
                "--clients",
                "1",
                "2",
                "--duration",
                "1",
                "--scenarios",
                "cheap",
                "cycle",
                "--work-ms",
                "1",
                "--server-pid",
                str(os.getpid()),
                "--cgroup-root",
                "/sys/fs/cgroup",
                "--out",
                str(out),
            ],
            cwd=project,
            capture_output=True,
            text=True,
            timeout=60,
            env={**os.environ, "PYTHONPATH": str(project)},
        )
    finally:
        server.shutdown()
    assert result.returncode == 0, result.stderr
    report = json.loads(out.read_text())
    stages = report["stages"]
    assert [(s["scenario"], s["clients"]) for s in stages] == [
        ("cheap", 1),
        ("cheap", 2),
        ("cycle", 1),
        ("cycle", 2),
    ]
    assert all(s["completed"] > 0 and not s["errors"] for s in stages)
    assert "409" in stages[2]["requests"]["create"]["codes"]
    assert stages[2]["queue_wait_ms"]["max"] >= 50
    assert "p95" in stages[0]["requests"]["health"]["latency_ms"]
    assert stages[0]["resources"]["cpu_mean_pct_one_core"] >= 0


def test_skill_assets_are_referenced() -> None:
    """Каждый ассет и справочник упомянут в SKILL.md и существует."""
    text = (SKILL / "SKILL.md").read_text()
    for path in sorted([*SKILL.glob("assets/*.*"), *SKILL.glob("references/*.md")]):
        name = path.relative_to(SKILL).as_posix()
        assert name in text, name
