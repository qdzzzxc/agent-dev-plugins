# Harness

Готовые куски в скилле:

| Файл | Что это | Куда положить в проекте |
|---|---|---|
| `assets/resource_monitor.py` | Замер CPU, памяти, потоков, GPU по cgroup v2 и nvidia-smi | `scripts/resource_monitor.py` |
| `assets/collect_env.py` | Паспорт окружения: CPU, RAM, GPU/VRAM, ОС, Docker, образ | `scripts/collect_env.py`, запускать с хоста |
| `assets/load_test_template.py` | Каркас генератора: ступени, сценарии, health-проба, JSON | `scripts/load_test.py` |
| `assets/compose.loadtest.yml` | Сервисы `loadtest-server` и `loadtest` с профилем `tools` | в локальный compose проекта |

Копируй файлы, а не пиши заново: замер уже проверен, а одинаковый формат JSON позволяет
сравнивать отчёты разных сервисов команды.

## Layout

```
loadtest (генератор) ──HTTP──▶ loadtest-server (сервис)
   │  pid + network: service:loadtest-server   cpus / mem_limit / GPU = limit пода
   │  /sys/fs/cgroup → /host-cgroup:ro
   └─ resource_monitor: cgroup сервера, /proc/1, nvidia-smi
```

- Генератор в **отдельном контейнере**: его CPU не попадает в замер сервера.
- `pid: "service:loadtest-server"` — PID 1 в генераторе = главный процесс сервера;
  `Target.from_pid(1, "/host-cgroup")` находит его cgroup.
- `network_mode: "service:loadtest-server"` — генератор обращается к серверу через
  `localhost`: в шаблоне и compose не нужны имена хостов.
- `cgroup: host` и монтирование `/sys/fs/cgroup` read-only дают счётчики cgroup v2.
- Нужен Linux с cgroup v2. На macOS/Windows (Docker Desktop) замер ресурсов не работает:
  гоняй на Linux-машине или VM, иначе отчёт без ресурсов неполон.

## Monitor fields

| Поле | Смысл |
|---|---|
| `cpu_limit_cores`, `memory_max_mib` | Лимиты, реально выданные серверу (сверка с карточкой) |
| `cpu_mean_pct_one_core`, `cpu_peak_pct_one_core` | 100 = одно ядро; пик по выборке |
| `cpu_throttled_periods_pct`, `cpu_throttled_s` | Упирается ли сервис в лимит CPU |
| `memory_start_mib`, `memory_peak_sampled_mib` | Память cgroup, включая файловый кеш |
| `memory_peak_cgroup_mib` | Точный пик `memory.peak` с создания контейнера (ядро 5.19+) |
| `memory_anon_*` | Память без файлового кеша: ближе к тому, что убьёт OOM |
| `oom_kills` | Были ли OOM за жизнь контейнера |
| `threads_peak_sampled`, `processes_peak_sampled` | Все потоки и процессы cgroup (воркеры тоже) |
| `gpu.<idx>` | Модель, VRAM всего, утилизация средняя/пик, VRAM старт/пик, мощность пик |

Без GPU поле `gpu` пустое — в отчёте это «GPU не используется», а не пропуск.

## Inputs and dependencies

- Основной прогон — на детерминированных данных: записанные ответы внешних API
  (cassette), фикстуры, фиксированный набор входных файлов. Иначе два прогона несравнимы.
- Отдельный прогон — с настоящими хранилищами, которые будут в проде (БД, S3/MinIO,
  MLflow, Qdrant): они меняют задержку и память. Ресурсы самих хранилищ монитор не мерит —
  так и напиши.
- Ключи — из окружения или Vault, не в коде. Шаблон берёт `LOAD_API_KEY`.

## After the run

```bash
docker ps -s --filter name=loadtest-server            # записываемый слой
docker logs <контейнер> 2>&1 | wc -c                  # объём логов за тест
docker compose ... run --rm --no-deps --entrypoint du loadtest -sb /data/measured
python scripts/collect_env.py --image my-service:loadtest-local --out reports/env.json
```

## Troubleshooting

- Ступень с ошибками — не повод менять параметры молча. В отчёте: какая ступень, какие
  коды, что в логах сервера.
- `cpu_throttled_periods_pct` высокий при низком `cpu_mean` — короткие всплески упираются
  в квоту: смотри на p95, а не на среднее CPU.
- `memory_peak_cgroup_mib` сильно выше выборочного пика — краткий всплеск между
  выборками; для limit бери `memory.peak`.
