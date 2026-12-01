#!/usr/bin/env python3
"""Проверяет структуру маркетплейса, плагинов и скиллов этого репозитория.

Запуск: python3 scripts/validate.py
Зависимости: только стандартная библиотека.
"""

from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MARKETPLACE = ROOT / ".claude-plugin" / "marketplace.json"

KEBAB_CASE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
SEMVER = re.compile(r"^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)*$")
MARKDOWN_LINK = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
SKILL_REFERENCE = re.compile(r"\$([a-z0-9-]+)")
FRONTMATTER_KEY = re.compile(r"^([A-Za-z][\w-]*):\s*(.*)$")

MAX_DESCRIPTION = 1024

errors: list[str] = []
warnings: list[str] = []


def fail(where: Path | str, message: str) -> None:
    location = where.relative_to(ROOT) if isinstance(where, Path) else where
    errors.append(f"{location}: {message}")


def warn(where: Path | str, message: str) -> None:
    location = where.relative_to(ROOT) if isinstance(where, Path) else where
    warnings.append(f"{location}: {message}")


def load_json(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        fail(path, "файл отсутствует")
    except json.JSONDecodeError as exc:
        fail(path, f"невалидный JSON: {exc}")
    return None


def parse_frontmatter(path: Path) -> dict[str, str] | None:
    """Разбирает YAML-фронтматтер простого вида `ключ: значение`."""
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0].strip() != "---":
        fail(path, "нет YAML-фронтматтера в начале файла")
        return None
    try:
        end = lines.index("---", 1)
    except ValueError:
        fail(path, "фронтматтер не закрыт строкой ---")
        return None

    fields: dict[str, str] = {}
    for raw in lines[1:end]:
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        match = FRONTMATTER_KEY.match(raw)
        if not match:
            fail(path, f"строка фронтматтера не в формате `ключ: значение`: {raw!r}")
            continue
        key, value = match.group(1), match.group(2).strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        fields[key] = value
    return fields


def check_links(skill_md: Path, skill_dir: Path) -> None:
    text = skill_md.read_text(encoding="utf-8")
    for target in MARKDOWN_LINK.findall(text):
        link = target.split("#", 1)[0].strip()
        if not link or "://" in link or link.startswith("mailto:"):
            continue
        if link.startswith("/") or link.startswith("../"):
            fail(skill_md, f"ссылка выходит за каталог скилла: {link}")
            continue
        if not (skill_dir / link).exists():
            fail(skill_md, f"битая ссылка: {link}")


def check_skill(skill_dir: Path, seen: dict[str, Path]) -> None:
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        fail(skill_dir, "нет SKILL.md")
        return

    fields = parse_frontmatter(skill_md)
    if fields is None:
        return

    name = fields.get("name")
    description = fields.get("description")

    if not name:
        fail(skill_md, "во фронтматтере нет поля name")
    else:
        if name != skill_dir.name:
            fail(skill_md, f"name={name!r} не совпадает с каталогом {skill_dir.name!r}")
        if not KEBAB_CASE.match(name):
            fail(skill_md, f"name={name!r} должен быть в kebab-case")
        if name in seen:
            fail(skill_md, f"дубликат имени скилла, уже объявлен в {seen[name].relative_to(ROOT)}")
        else:
            seen[name] = skill_md

    if not description:
        fail(skill_md, "во фронтматтере нет поля description")
    elif len(description) > MAX_DESCRIPTION:
        fail(skill_md, f"description длиннее {MAX_DESCRIPTION} символов ({len(description)})")
    elif len(description) < 80:
        warn(skill_md, "слишком короткий description: агент хуже поймёт, когда применять скилл")

    known = {"name", "description", "license", "allowed-tools", "metadata"}
    for key in sorted(set(fields) - known):
        warn(skill_md, f"необычное поле фронтматтера: {key}")

    check_links(skill_md, skill_dir)

    if not (skill_dir / "agents" / "openai.yaml").is_file():
        warn(skill_dir, "нет agents/openai.yaml (конвенция репозитория)")


def check_handoffs(seen: dict[str, Path]) -> None:
    """Подсказки вида $skill-name должны указывать на существующий скилл.

    Скиллы намеренно развязаны: отсутствие соседа не ломает работу, но опечатка
    в имени делает подсказку бесполезной, поэтому имена проверяем.
    """
    for skill_md in sorted(seen.values()):
        text = skill_md.read_text(encoding="utf-8")
        for reference in sorted(set(SKILL_REFERENCE.findall(text))):
            if reference not in seen:
                fail(skill_md, f"подсказка ${reference} указывает на неизвестный скилл")
            elif reference == skill_md.parent.name:
                warn(skill_md, "скилл ссылается сам на себя")
        if "$" in text and "## Adjacent skills" not in text:
            warn(skill_md, "подсказки на другие скиллы вне секции `## Adjacent skills`")


def check_text_hygiene() -> None:
    """Ищет смешанные алфавиты внутри слова и невидимые символы.

    Слово вроде `автoформатирование` с латинской `o` выглядит нормально, но ломает
    поиск и ревью. Это та же проверка, которую скилл configure-python-quality
    требует держать в pre-commit.
    """
    cyrillic = re.compile(r"[а-яёА-ЯЁ]")
    latin = re.compile(r"[a-zA-Z]")
    word = re.compile(r"[^\W\d_]+", re.UNICODE)

    for path in sorted((ROOT / "plugins").rglob("*.md")):
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            for token in word.findall(line):
                if cyrillic.search(token) and latin.search(token):
                    fail(path, f"строка {number}: смешанный алфавит в слове {token!r}")
            for char in line:
                if unicodedata.category(char) == "Cf" or char in " ​":
                    fail(path, f"строка {number}: невидимый символ U+{ord(char):04X}")


def check_no_urls() -> None:
    """Запрещает адреса в скиллах и имена внутренних хостов во всём репозитории.

    Скилл не должен быть источником правды об инфраструктуре: адреса переезжают, а копия
    в кэше агента остаётся. Вместо адреса пишем путь проекта и отсылаем к remote
    репозитория. Исключение одно — loopback в health-check примерах.
    """
    url = re.compile(r"\b[a-z][a-z0-9+.-]*://(?!localhost|127\.0\.0\.1)", re.IGNORECASE)
    ssh_remote = re.compile(r"\bgit@[\w.-]+:")
    # Собрано из частей, чтобы сам валидатор не попал под собственную проверку.
    internal_domains = ["rt-" + "ib.ru", "soc-" + "gitlab", "soc-" + "pymirror"]
    internal_host = re.compile("|".join(re.escape(d) for d in internal_domains), re.IGNORECASE)

    for path in sorted((ROOT / "plugins").rglob("*")):
        if not path.is_file():
            continue
        try:
            content = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for number, line in enumerate(content.splitlines(), 1):
            if url.search(line) or ssh_remote.search(line):
                fail(path, f"строка {number}: адрес в скилле, укажите путь проекта без хоста")

    for path in sorted(ROOT.rglob("*")):
        if not path.is_file() or ".git/" in str(path.relative_to(ROOT)) + "/":
            continue
        if path.suffix not in {".md", ".py", ".sh", ".yml", ".yaml", ".json", ".toml", ".ini"}:
            continue
        try:
            content = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for number, line in enumerate(content.splitlines(), 1):
            if internal_host.search(line):
                fail(path, f"строка {number}: имя внутреннего хоста")


def check_plugin(plugin_dir: Path, entry: dict, seen: dict[str, Path]) -> tuple[str, list[str]] | None:
    manifest_path = plugin_dir / ".claude-plugin" / "plugin.json"
    manifest = load_json(manifest_path)
    if manifest is None:
        return None

    name = manifest.get("name")
    if name != entry.get("name"):
        fail(manifest_path, f"name={name!r} не совпадает с записью маркетплейса {entry.get('name')!r}")
    if not isinstance(name, str) or not KEBAB_CASE.match(name or ""):
        fail(manifest_path, f"name={name!r} должен быть в kebab-case")

    # Версию намеренно не задаём: она резолвится из commit SHA, и команда получает
    # обновления сразу после git pull. См. CONTRIBUTING.md.
    version = manifest.get("version")
    if version is not None:
        if not isinstance(version, str) or not SEMVER.match(version):
            fail(manifest_path, f"version={version!r} должен быть semver, например 1.2.3")
        warn(manifest_path, "задана version: обновления придут только после её повышения")
    if "version" in entry:
        fail(MARKETPLACE, f"{entry.get('name')}: не задавайте version в marketplace.json")

    if not manifest.get("description"):
        warn(manifest_path, "нет description")

    dependencies: list[str] = []
    for dependency in manifest.get("dependencies", []):
        dependencies.append(dependency["name"] if isinstance(dependency, dict) else dependency)

    skills_dir = plugin_dir / "skills"
    if not skills_dir.is_dir():
        # Мета-плагин: своих скиллов нет, только зависимости.
        if not dependencies:
            fail(plugin_dir, "нет каталога skills/ и нет dependencies")
        else:
            print(f"  плагин {name}: мета, тянет {', '.join(dependencies)}")
        return name, dependencies

    skill_dirs = sorted(p for p in skills_dir.iterdir() if p.is_dir())
    if not skill_dirs:
        fail(skills_dir, "каталог пуст")

    for skill_dir in skill_dirs:
        check_skill(skill_dir, seen)

    for stray in sorted(p for p in skills_dir.iterdir() if p.is_file()):
        warn(stray, "лишний файл в skills/, скиллы должны лежать в подкаталогах")

    suffix = f", зависит от {', '.join(dependencies)}" if dependencies else ""
    print(f"  плагин {name}: скиллов — {len(skill_dirs)}{suffix}")
    return name, dependencies


def check_dependencies(graph: dict[str, list[str]]) -> None:
    for name, dependencies in graph.items():
        for dependency in dependencies:
            if dependency == name:
                fail(MARKETPLACE, f"{name}: зависит сам от себя")
            elif dependency not in graph:
                fail(MARKETPLACE, f"{name}: зависимость {dependency!r} отсутствует в маркетплейсе")

    # Циклы в dependencies Claude Code не разрешает, поэтому ищем их до установки.
    state: dict[str, int] = {}

    def visit(node: str, trail: list[str]) -> None:
        if state.get(node) == 1:
            cycle = " -> ".join(trail[trail.index(node):] + [node])
            fail(MARKETPLACE, f"цикл в зависимостях: {cycle}")
            return
        if state.get(node) == 2:
            return
        state[node] = 1
        for dependency in graph.get(node, []):
            if dependency in graph:
                visit(dependency, trail + [node])
        state[node] = 2

    for node in graph:
        visit(node, [])


def main() -> int:
    print(f"Проверка {ROOT}")
    marketplace = load_json(MARKETPLACE)
    if marketplace is None:
        return report()

    name = marketplace.get("name")
    if not isinstance(name, str) or not KEBAB_CASE.match(name or ""):
        fail(MARKETPLACE, f"name={name!r} должен быть в kebab-case")
    if not isinstance(marketplace.get("owner"), dict) or not marketplace["owner"].get("name"):
        fail(MARKETPLACE, "нет owner.name")

    plugins = marketplace.get("plugins")
    if not isinstance(plugins, list) or not plugins:
        fail(MARKETPLACE, "plugins должен быть непустым списком")
        return report()

    seen: dict[str, Path] = {}
    graph: dict[str, list[str]] = {}
    for index, entry in enumerate(plugins):
        label = f"plugins[{index}]"
        if not isinstance(entry, dict):
            fail(MARKETPLACE, f"{label}: должен быть объектом")
            continue

        entry_name = entry.get("name")
        if not isinstance(entry_name, str) or not KEBAB_CASE.match(entry_name or ""):
            fail(MARKETPLACE, f"{label}: name={entry_name!r} должен быть в kebab-case")
        if entry_name in graph:
            fail(MARKETPLACE, f"{label}: дубликат имени плагина {entry_name!r}")

        source = entry.get("source")
        if not isinstance(source, str) or not source.startswith("./"):
            fail(MARKETPLACE, f"{label}: source должен быть локальным путём вида ./<каталог>")
            continue
        if ".." in Path(source).parts:
            fail(MARKETPLACE, f"{label}: source не должен выходить за корень маркетплейса")
            continue

        plugin_dir = ROOT / source
        if not plugin_dir.is_dir():
            fail(MARKETPLACE, f"{label}: каталог {source} не найден")
            continue

        result = check_plugin(plugin_dir, entry, seen)
        if result is not None:
            graph[result[0]] = result[1]

    check_dependencies(graph)
    check_text_hygiene()
    check_no_urls()
    check_handoffs(seen)

    listed = {ROOT / entry["source"] for entry in plugins if isinstance(entry.get("source"), str)}
    for plugin_dir in sorted((ROOT / "plugins").glob("*")):
        if plugin_dir.is_dir() and plugin_dir not in listed:
            fail(plugin_dir, "каталог плагина не объявлен в marketplace.json")

    print(f"  всего скиллов: {len(seen)}")
    return report()


def report() -> int:
    for message in warnings:
        print(f"ПРЕДУПРЕЖДЕНИЕ  {message}")
    for message in errors:
        print(f"ОШИБКА  {message}")
    if errors:
        print(f"\nПровалено: {len(errors)} ошибок, {len(warnings)} предупреждений")
        return 1
    print(f"\nOK: ошибок нет, предупреждений — {len(warnings)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
