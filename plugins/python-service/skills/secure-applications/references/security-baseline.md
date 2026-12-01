# Security baseline

## Secrets

- Не читать и не коммитить реальные .env, .env.*, PEM, SSH keys или credentials.
- Не хранить пароли, токены или API keys в коде, открытом env-файле, notebook output, image layer, artifact или log.
- Хранить секреты в HashiCorp Vault и получать через Vaulty.
- Предпочитать Vault AppRole для сервиса. Рассматривать VAULT_TOKEN только как deprecated compatibility fallback.
- Передавать Vault URL, role ID, secret ID, mount и AppRole mount через runtime environment/secret injection.
- Использовать динамические Database credentials, TTL cache и context paths Vaulty там, где это соответствует системе.
- Не подставлять секрет в исключение, URL, metric label, trace attribute или возвращаемое API body.

## Authentication and RBAC

- Разделять authentication и authorization.
- Сравнивать API keys constant-time через secrets.compare_digest.
- Возвращать одинаково нейтральный 401 для отсутствующего и неизвестного ключа; не раскрывать username или ожидаемый формат секрета.
- Вычислять permissions deny-by-default. Неизвестная роль не должна расширять права.
- Представлять effective policies неизменяемым набором.
- Размещать типизированную Security dependency рядом с endpoint.
- Считать endpoint без security dependency публичным и явно проверять намерение.
- Проверять ROOT/admin bypass отдельно и покрывать security-тестом.
- Не блокировать event loop синхронным Vault I/O; выносить вызов и ограничивать concurrency.

## HTTP and errors

- Валидировать request body Pydantic-моделью и ограничивать длины/диапазоны.
- Использовать RFC 9457 Problem Details для ожидаемых ошибок.
- Удалять исходное input из validation errors, если оно может содержать секрет.
- Возвращать нейтральное описание для 5xx; сохранять traceback только в server logs/traces.
- Не возвращать str(exception) клиенту.
- Не включать секреты и персональные данные в OpenAPI examples.
- Ограничивать CORS, redirects, uploads и outbound destinations по реальной потребности.

## Logging and observability

- Не использовать print в application functions.
- Не логировать Authorization, X-API-Key, cookies, Vault data, prompt body или полный provider response.
- Использовать request ID для корреляции, но не как metric label.
- Ограничивать metric cardinality и нормализовать route labels.
- Защищать /metrics в соответствии с network boundary; не публиковать её в интернет автоматически.

## CI/CD and supply chain

- Хранить CI secrets в documented group/project scope; включать Masked и Protected, когда secret нужен только protected branches/tags.
- Передавать npm token в Docker через BuildKit secret, не ARG.
- Не печатать shell tracing вокруг secret commands.
- Пиновать versioned CI template tag из текущего project или доступного central source. Если source недоступен, не утверждать, что tag актуален.
- Проверять detect-private-key, dependency lock, image provenance и test/lint/security jobs.
- Не загружать непроверенные executable artifacts или dependencies во время review.

## Containers

- Запускать application от non-root user.
- Не копировать .env, credentials, VCS metadata и лишние build files в context/image.
- Использовать multi-stage или минимальный runtime image, immutable production tag и health checks.
- Не встраивать registry/Vault credentials в layer.
- Предпочитать password-stdin там, где CLI позволяет, чтобы secret не появился в process arguments.

## Agent operational controls

Применять ограничения из внутреннего code-agents baseline:

- не читать secret files;
- не использовать curl, wget или nc без явной необходимости и разрешения;
- не обходить permission mode;
- не выполнять force push;
- спрашивать разрешение перед push, установкой пакетов и внешним fetch.

## Severity

- Critical: непосредственный путь к массовому compromise, arbitrary code execution или утечке ключевых production secrets.
- High: реалистичный обход auth, значимая data exposure или takeover при достижимых условиях.
- Medium: ограниченная эксплуатация, важный defense gap или нарушение обязательного control с измеримым impact.
- Low: hardening gap с малым impact или сложными preconditions.
- Policy: командное правило без доказанного security impact; не завышать severity.
