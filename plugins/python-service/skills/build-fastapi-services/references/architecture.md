# FastAPI architecture baseline

Источник шаблона: проект ml/templates/fast_api_template во внутреннем GitLab. Адрес хоста брать из remote текущего репозитория, а не из этого файла.

## Project shape

Ориентироваться на разделение:

~~~text
main.py
src/
  app/
    core/lifespan.py
    dependencies/
    routers/
    schemas/
    factory.py
  config/
deploy/
pyproject.toml
ruff.toml
mypy.ini
pytest.ini
~~~

- Оставлять main.py тонким ASGI entrypoint.
- Собирать FastAPI в create_app(settings=...) для изолированных тестов.
- Загружать name, version и description из pyproject.toml через toolbox.project.
- Подключать routers через versioned prefix, по умолчанию /api/v1.

## Configuration and secrets

- Описывать HTTP configuration Pydantic BaseModel.
- Делать корневой Settings наследником VaultSettings.
- Использовать ContextField для environment/stage, чтобы подставлять stage в Vault paths.
- Делать secret subsystems обязательными вложенными VaultSettings, наследующими Vault client/context родителя.
- Использовать AppRole как основной auth:

  - ENVIRONMENT;
  - VAULT_URL;
  - VAULT_MOUNT;
  - VAULT_ROLE_ID;
  - VAULT_SECRET_ID;
  - VAULT_APPROLE_MOUNT.

- Не возвращаться к VAULT_TOKEN из старых example.env/compose без явной compatibility причины.
- Кэшировать Settings на process lifetime только если runtime rotation semantics это допускают. VaultField может иметь отдельный TTL.

## Factory and lifespan

- Добавлять RequestContextMiddleware и RFC 9457 handlers из toolbox.fastapi.
- Сохранять только необходимые typed objects в app.state.
- Инициализировать logging до остальных ресурсов.
- Создавать HTTP clients, DB pools и ML models перед yield lifespan.
- Закрывать созданные ресурсы в finally после yield.
- Измерять startup через toolbox.timing.Timer.
- Ограничивать concurrency синхронных Vault cache misses и не блокировать async event loop.

## API contracts

- Разделять routers, schemas и dependencies.
- Типизировать request/response Pydantic models и задавать полезные Field constraints.
- Использовать конкретный status code и response documentation.
- Возвращать expected domain errors через ProblemDetailsException.
- Добавлять stable problem type URN и optional X-Error-Code.
- Не отдавать validation input, traceback или raw exception для 5xx.
- Добавлять request_id и instance server-side через общий handler.

## Authentication and RBAC

- Получать API key из X-API-Key; Bearer оставлять только для compatibility, явно требуемой contract или существующим client behavior.
- При одновременной передаче схем иметь определённый приоритет.
- Сравнивать keys через secrets.compare_digest и не выходить из цикла раньше времени.
- Представлять Principal frozen dataclass со slots и frozenset policies.
- Объединять policies всех roles; неизвестную role трактовать как empty permissions.
- Делать require_policies factory и typed aliases вроде ReadPrincipal/WritePrincipal.
- Размещать alias в endpoint signature. Endpoint без него публичен.
- Выделять ROOT bypass явно и тестировать.
- Логировать failed auth без key value; включать request_id и минимальный username только для authorization failure.

## Health

- Давать liveness /health через toolbox.fastapi без Vault и внешних dependencies.
- Добавлять readiness для дешёвых проверок обязательных dependencies.
- Не превращать liveness в дорогой network fan-out.
- Отключать docs/reDoc в production по configuration, если это требует deployment policy.

## Toolbox reuse

Использовать публичные API вместо копирования инфраструктуры:

| Задача | API |
|---|---|
| request context | RequestContextMiddleware, get_request_id |
| errors | build_problem_details_handlers, ProblemDetailsException |
| liveness | create_health_router |
| logging | LoggingConfig, setup_logging |
| metadata | load_toml_metadata |
| timing | Timer |
| observability | setup_observability |
| LiteLLM context | LiteLLMConfig, litellm_session |

## Snapshot and drift

Архивный FastAPI template использует Python 3.12, FastAPI, Pydantic 2, toolbox[fastapi], Vaulty 2.5.0 и uv. Считать это snapshot, а не вечным latest. Сохранять lock/constraints проекта и проверять internal package API перед upgrade.
