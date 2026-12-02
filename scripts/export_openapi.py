import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.main import app  # noqa: E402

path = ROOT / "docs/openapi.json"
content = json.dumps(app.openapi(), ensure_ascii=False, indent=2) + "\n"
if "--check" in sys.argv:
    if not path.exists() or path.read_text(encoding="utf-8") != content:
        raise SystemExit("OpenAPI snapshot differs; run python scripts/manage.py openapi")
else:
    path.write_text(content, encoding="utf-8")
