"""Build the HACS archive and a config-relative Home Assistant release."""

import json
import zipfile
from pathlib import Path

root = Path("custom_components/callbridge")
version = json.loads((root / "manifest.json").read_text())["version"]
blueprints = Path("blueprints/automation/callbridge")
files = sorted(
    path
    for path in root.rglob("*")
    if path.is_file() and not any(s.startswith((".", "__pycache__")) for s in path.parts)
)
required = {
    "manifest.json",
    "__init__.py",
    "frontend/panel.js",
    "frontend/voice.js",
    "brand/icon.png",
    "brand/logo.png",
    "brand/dark_logo.png",
}
for manual in (False, True):
    name = f"CallBridge-HA-v{version}.zip" if manual else "callbridge.zip"
    prefix = root if manual else Path()
    with zipfile.ZipFile(name, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            archive.write(path, prefix / path.relative_to(root))
        if manual:
            for lang in ("en", "de"):
                archive.write(blueprints / f"door_{lang}.yaml")
    with zipfile.ZipFile(name) as archive:
        assert archive.testzip() is None
        assert {(prefix / item).as_posix() for item in required} <= set(archive.namelist())
