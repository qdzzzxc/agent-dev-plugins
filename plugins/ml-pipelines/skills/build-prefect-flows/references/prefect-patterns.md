# Prefect flow patterns

Источник шаблона: проект ml/templates/prefect-template во внутреннем GitLab. Адрес хоста брать из remote текущего репозитория, а не из этого файла.

## Structure

~~~text
src/
  main.py
  utilities/prefect_utils.py
prefect/
  prefect.test.yaml
  prefect.prod.yaml
Dockerfile
pyproject.toml
~~~

- Использовать Python 3.12+, uv и Prefect 3.
- Держать flow entrypoint в importable module.
- Выносить reusable wrappers вроде no_cache_task в utilities.

## Flow and tasks

- Помечать @flow верхнеуровневую orchestration function.
- Разбивать работу на @task только когда отдельные status, retries, logs или cache имеют смысл.
- Аннотировать все task/flow inputs и outputs.
- Использовать get_run_logger() внутри flow/task вместо обычного logger для Prefect UI.
- Не включать log_prints=True как оправдание print; application code должен логировать явно.

## Caching

Default Prefect cache может вернуть старый result при одинаковых arguments. Для side-effecting или freshness-sensitive task использовать:

~~~python
from collections.abc import Callable
from typing import Any

from prefect import task
from prefect.cache_policies import NO_CACHE

def no_cache_task(*args: Any, **kwargs: Any) -> Callable[..., Any]:
    """Создаёт Prefect task с отключённым кешированием."""
    kwargs.setdefault("cache_policy", NO_CACHE)
    return task(*args, **kwargs)
~~~

Отключать cache для:

- чтения текущих DB/API/file данных;
- write/update/delete side effects;
- Prefect Variable get/set, когда нужна актуальность;
- non-deterministic computations.

Не отключать cache автоматически для pure expensive function. Настроить валидный cache key и expiration, если reuse безопасен.

## State

- Использовать Prefect Variable для небольших JSON-serializable cursors, last_id, timestamps и comparison state.
- Задавать stable names с project/flow namespace.
- Валидировать JSON после чтения и обрабатывать missing/old schema.
- Использовать overwrite осознанно.
- Не хранить large datasets, model weights или secrets в Variable.

## Retries and side effects

- Классифицировать transient и permanent errors.
- Настраивать retry count/delay только для transient errors.
- Делать writes idempotent с operation key, upsert, transaction или deduplication.
- Не повторять non-idempotent external action без guard.
- Сохранять progress/checkpoint там, где partial batch должен продолжаться.

## Example verification

Для stateful flow выполнить локально два раза:

~~~text
uv sync --extra dev
uv run prefect server start
uv run python -m src.main
uv run python -m src.main
~~~

Во втором run проверить чтение предыдущего state и новые logs. Не делать это против production Prefect.

## Production review

- Empty input даёт определённый результат.
- Timezone-aware datetime используется для run metadata.
- Schema drift и malformed previous state обработаны.
- Task boundaries не передают чрезмерно большие objects через orchestration backend.
- Logs содержат counts/IDs без sensitive payload.
- Schedules, concurrency и max active behavior исключают unwanted overlap.
- Backfill не дублирует side effects.
