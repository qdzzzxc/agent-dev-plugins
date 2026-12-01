# FastAPI template adaptation checklist

## Required edits

1. Найти все TODO командой rg "TODO" .
2. Заменить name, version и description в pyproject.toml.
3. Заменить service name во всех images, containers, networks и observability resources.
4. Настроить AppRole runtime variables и удалить token-only examples.
5. Заменить Vault KV path, API key users, roles и policies.
6. Удалить демонстрационный examples router и schemas.
7. Добавить domain routers, request/response models и typed dependencies.
8. Настроить registry image и service CI template, закреплённый в текущем project или central template source.
9. Добавить readiness для обязательных dependencies.
10. Настроить test/prod compose, resource limits, healthcheck и external network.

## Tests

- App factory создаётся с test Settings без real Vault/network.
- Public liveness не вызывает Vault.
- Missing и invalid key дают neutral 401.
- Known user получает union policies своих roles.
- Unknown role не даёт permissions.
- Required policy даёт 403, ROOT проходит.
- Validation error не возвращает sensitive input.
- Domain Problem Details содержит stable type/status и request_id.
- Internal exception даёт neutral 5xx, traceback остаётся в logs.
- Lifespan закрывает все созданные resources.
- Request ContextVar сбрасывается между requests.

## Quality commands

Использовать команды текущего repository. Архивный baseline:

~~~text
uv run ruff check . --config ruff.toml
uv run ruff format --check .
uv run mypy src main.py examples --explicit-package-bases
uv run pytest
~~~

Template pytest.ini задаёт strict config/markers, branch coverage и 85 percent threshold. Не снижать threshold без обоснования.

## Deployment review

- Docker runtime user non-root.
- uv sync запускается frozen и without dev dependencies.
- Build context не включает .env/secret files.
- Production image имеет immutable version, test может иметь test-latest.
- healthcheck использует localhost и bounded timeout.
- Memory reservations/limits соответствуют service workload.
- Compose не содержит VAULT_TOKEN, если service migrated to AppRole.
- Production docs, CORS и public ports соответствуют threat model.
