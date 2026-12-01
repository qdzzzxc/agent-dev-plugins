import sys

# Ассеты импортируются из каталога скилла: __pycache__ попал бы в установку плагина.
sys.dont_write_bytecode = True
from pathlib import Path

SKILL = Path(__file__).resolve().parents[2] / "plugins" / "python-service" / "skills" / "load-test-services"
sys.path.insert(0, str(SKILL / "assets"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
