"""Ступенчатая нагрузка на <сервис>: <сценарии одной строкой>.

Шаблон из скилла load-test-services. Скопируй в `scripts/load_test.py`, рядом положи
`resource_monitor.py`, заполни места с TODO. Каркас уже умеет: ступени по числу клиентов,
health-пробу раз в 0,5 с, коды и p50/p95/p99/max по видам запросов, замер ресурсов
сервера на каждой ступени, JSON после каждой ступени и код выхода 1 при ошибках.

    python -m scripts.load_test --base-url http://localhost:8000 --clients 1 8 32 --duration 30

Сценарий — функция `async (ctx) -> bool`: True, если операция завершилась и результат
проверен. Два готовых вида сценариев ниже: короткий цикл (`cycle`) и долгая задача с потоком
прогресса и опросом (`job`). Ненужное удали.
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import json
import math
import os
import time
from collections import Counter, defaultdict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from scripts.resource_monitor import Monitor, Target

HEALTH_PATH = "/health"  # TODO: путь health сервиса
BUSY_CODES = {409, 429, 503}  # «занято, повтори позже» — не ошибка, а очередь


def latency(samples: list[float]) -> dict[str, float]:
    ordered = sorted(samples)
    return {
        name: round(1000 * ordered[math.ceil(len(ordered) * q) - 1], 2)
        for name, q in (("p50", 0.5), ("p95", 0.95), ("p99", 0.99), ("max", 1.0))
        if ordered
    }


@dataclass
class Stats:
    times: dict[str, list[float]] = field(default_factory=lambda: defaultdict(list))
    codes: dict[str, Counter[str]] = field(default_factory=lambda: defaultdict(Counter))
    operations: list[float] = field(default_factory=list)
    queue_waits: list[float] = field(default_factory=list)
    errors: Counter[str] = field(default_factory=Counter)

    async def request(
        self, client: httpx.AsyncClient, label: str, method: str, path: str, **kwargs: Any
    ) -> httpx.Response:
        start = time.monotonic()
        try:
            response = await client.request(method, path, **kwargs)
        except httpx.RequestError as exc:
            self.codes[label][type(exc).__name__] += 1
            raise
        else:
            self.codes[label][str(response.status_code)] += 1
            if response.status_code not in BUSY_CODES:
                response.raise_for_status()
            return response
        finally:
            self.times[label].append(time.monotonic() - start)


@dataclass
class Context:
    client: httpx.AsyncClient
    stats: Stats
    index: int  # номер клиента: по нему раскладывай входные данные по кругу
    iteration: int
    deadline: float
    args: argparse.Namespace


Scenario = Callable[[Context], Awaitable[bool]]


# ---------------- сценарии ----------------


async def cheap(ctx: Context) -> bool:
    """Дешёвый запрос: потолок обвязки (статус, чтение)."""
    await ctx.stats.request(ctx.client, "status", "GET", "/status")  # TODO
    return True


async def cycle(ctx: Context) -> bool:
    """Короткий бизнес-цикл с проверкой результата (как прогон агента в blue-sec-benchmark)."""
    started = time.monotonic()
    created = await ctx.stats.request(ctx.client, "create", "POST", "/items", json={})  # TODO
    while created.status_code in BUSY_CODES:  # очередь: ждём, сколько просит сервер
        if time.monotonic() >= ctx.deadline:
            return False
        delay = float(created.headers.get("retry-after", 1))
        await asyncio.sleep(min(delay, max(0.0, ctx.deadline - time.monotonic())))
        created = await ctx.stats.request(ctx.client, "create", "POST", "/items", json={})
    ctx.stats.queue_waits.append(time.monotonic() - started)
    await asyncio.sleep(ctx.args.work_ms / 1000)  # время работы клиента внутри операции
    result = await ctx.stats.request(ctx.client, "result", "GET", "/items/1")  # TODO
    if result.json().get("ok") is not True:  # TODO: настоящая проверка результата
        raise ValueError("incorrect result")
    ctx.stats.operations.append(time.monotonic() - started)
    return True


async def job(ctx: Context) -> bool:
    """Долгая задача: поставить, держать поток прогресса, опрашивать статус (как суммаризатор)."""
    started = time.monotonic()
    url = "/api/v1/jobs/<id>"  # TODO: вход по кругу: inputs[ctx.index % len(inputs)]
    await ctx.stats.request(ctx.client, "submit", "POST", url)

    async def stream() -> None:
        opened = time.monotonic()
        try:
            async with ctx.client.stream("GET", f"{url}/events") as response:
                ctx.stats.codes["stream open"][str(response.status_code)] += 1
                ctx.stats.times["stream open"].append(time.monotonic() - opened)
                async for _ in response.aiter_lines():
                    if time.monotonic() >= ctx.deadline:
                        return
        except httpx.HTTPError as exc:
            ctx.stats.codes["stream open"][type(exc).__name__] += 1

    async def poll() -> bool:
        while time.monotonic() < ctx.deadline:
            status = await ctx.stats.request(ctx.client, "status", "GET", url)
            if status.json().get("state") == "done":  # TODO: проверка готового результата
                ctx.stats.operations.append(time.monotonic() - started)
                return True
            await asyncio.sleep(2)
        return False

    _, done = await asyncio.gather(stream(), poll())
    return done


SCENARIOS: dict[str, Scenario] = {"cheap": cheap, "cycle": cycle, "job": job}


# ---------------- каркас ----------------


async def health_probe(client: httpx.AsyncClient, stats: Stats, stop: asyncio.Event) -> None:
    while not stop.is_set():
        try:
            await stats.request(client, "health", "GET", HEALTH_PATH)
        except httpx.HTTPError as exc:
            stats.errors[f"health:{type(exc).__name__}"] += 1
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(stop.wait(), 0.5)


async def stage(
    args: argparse.Namespace, target: Target | None, scenario: str, clients: int
) -> dict[str, Any]:
    stats = Stats()
    headers = {"X-API-Key": os.environ["LOAD_API_KEY"]} if "LOAD_API_KEY" in os.environ else {}
    limits = httpx.Limits(max_connections=clients * 3 + 5)
    async with (
        httpx.AsyncClient(
            base_url=args.base_url, headers=headers, timeout=60, limits=limits, trust_env=False
        ) as client,
        httpx.AsyncClient(base_url=args.base_url, timeout=15, trust_env=False) as probe,
    ):
        for _ in range(100):  # сервер должен быть готов до старта ступени
            with contextlib.suppress(httpx.HTTPError):
                if (await probe.get(HEALTH_PATH)).is_success:
                    break
            await asyncio.sleep(0.1)
        else:
            raise RuntimeError("Сервер не ответил на health")
        stop = asyncio.Event()
        start = time.monotonic()
        deadline = start + args.duration

        async def worker(index: int) -> int:
            done = 0
            try:
                while time.monotonic() < deadline:
                    ctx = Context(client, stats, index, done, deadline, args)
                    if not await SCENARIOS[scenario](ctx):
                        break
                    done += 1
            except (httpx.HTTPError, ValueError, KeyError) as exc:
                stats.errors[f"worker:{type(exc).__name__}"] += 1
            return done

        monitor = Monitor(target, args.interval, args.gpu_ids) if target else None
        async with contextlib.AsyncExitStack() as stack:
            if monitor:
                await stack.enter_async_context(monitor)
            probe_task = asyncio.create_task(health_probe(probe, stats, stop))
            counts = await asyncio.gather(*(worker(i) for i in range(clients)))
            elapsed = time.monotonic() - start
            stop.set()
            await probe_task
    return {
        "scenario": scenario,
        "clients": clients,
        "elapsed_s": round(elapsed, 3),
        "completed": sum(counts),
        "completed_per_s": round(sum(counts) / elapsed, 3),
        "clients_with_completions": sum(n > 0 for n in counts),
        "errors": dict(stats.errors),
        "operation_ms": latency(stats.operations),
        "queue_wait_ms": latency(stats.queue_waits),
        "resources": monitor.result() if monitor else "не измерено: нет --server-pid",
        "requests": {
            name: {
                "codes": dict(stats.codes[name]),
                "rps": round(len(times) / elapsed, 2),
                "latency_ms": latency(times),
            }
            for name, times in stats.times.items()
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--clients", nargs="+", type=int, default=[1, 8, 32])
    parser.add_argument("--duration", type=int, default=30, help="Секунды на ступень")
    parser.add_argument(
        "--scenarios", nargs="+", choices=list(SCENARIOS), default=["cheap", "cycle"]
    )
    parser.add_argument("--work-ms", type=float, default=50, help="Работа клиента внутри операции")
    parser.add_argument(
        "--server-pid", type=int, default=None, help="PID сервера (1 при pid: service)"
    )
    parser.add_argument(
        "--cgroup-root", default="/host-cgroup", help="cgroup v2 хоста в контейнере"
    )
    parser.add_argument("--gpu-ids", nargs="*", default=None, help="GPU сервера для nvidia-smi")
    parser.add_argument("--interval", type=float, default=0.5, help="Период выборки ресурсов, с")
    parser.add_argument("--out", type=Path, default=Path("reports/load_report.json"))
    args = parser.parse_args()
    target = Target.from_pid(args.server_pid, args.cgroup_root) if args.server_pid else None
    report: dict[str, Any] = {
        "started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "parameters": {k: str(v) if isinstance(v, Path) else v for k, v in vars(args).items()},
        "limits": target.limits() if target else None,
        "stages": [],
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    for scenario in args.scenarios:
        for clients in args.clients:
            row = asyncio.run(stage(args, target, scenario, clients))
            report["stages"].append(row)
            # После каждой ступени: упавшая верхняя ступень не уносит нижние.
            args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", "utf-8")
            print(scenario, clients, row["completed_per_s"], "операций/с", "ошибки", row["errors"])
    return int(any(row["errors"] for row in report["stages"]))


if __name__ == "__main__":
    raise SystemExit(main())
