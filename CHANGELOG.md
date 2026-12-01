# Changelog

Формат — Keep a Changelog 1.1.0, версии — Semantic Versioning 2.0.0.

Версии самих плагинов не пинятся в `plugin.json`: агент резолвит их из commit
SHA, поэтому команда получает обновления сразу после `git pull`. Номер релиза здесь — для
людей и для тегов репозитория.

## [0.2.0] - 2026-11-20

### Added

- Скилл `load-test-services` в плагине `python-service`: прогрев по инфраструктуре
  (агент закрывает по коду и машине всё, что может, человеку — одно сообщение с 5–7
  пунктами и готовыми вариантами), ступенчатый тест в Docker с лимитами пода, замер CPU,
  RAM, GPU/VRAM, потоков и диска, отчёт и заявка на ресурсы. Ассеты: генератор нагрузки,
  монитор ресурсов (cgroup v2, `nvidia-smi`), паспорт окружения, фрагмент Compose.
- Тесты исполняемых ассетов в `tests/` и задача CI `test:assets`.

## [0.1.0] - 2026-08-14

### Added

- Плагин `python-core`: скиллы `develop-python`, `configure-python-quality`,
  `manage-git-workflow` — конвенции Python 3.12+, качество кода и Git-процесс.
- Плагин `python-service`: скиллы `build-fastapi-services`, `containerize-python-apps`,
  `configure-gitlab-ci`, `instrument-observability`, `secure-applications` — путь сервиса
  в прод.
- Плагин `ml-pipelines`: скиллы `develop-ml-systems`, `build-prefect-flows` — модели,
  LLM и оркестрация данных.
- Мета-плагин `team-skills`, который ставит все три через `dependencies`.
- Скиллы отсылают к репозиториям-источникам шаблонов (`ml/templates/linter_configs`,
  `ml/templates/docker_templates`, `ml/templates/ci-templates` и шаблоны сервисов),
  а не носят копии файлов, которые устаревают молча.
- Каталог маркетплейса `ml-team` в `.claude-plugin/marketplace.json`.
- `scripts/setup.sh` — обновление клона и команды установки для Claude Code.
- `scripts/install-skills.sh` — раскладка скиллов симлинками или копиями для Codex
  и других агентов, с выбором плагинов и произвольного каталога.
- `scripts/validate.py` — проверка манифестов, фронтматтера, ссылок, зависимостей плагинов
  и циклов в них, имён в подсказках `$skill`, смешанных алфавитов и невидимых символов.
- Валидация структуры в GitLab CI на merge request и на пушах в ветку по умолчанию.
- Документация: README, CONTRIBUTING и AGENTS.md.
