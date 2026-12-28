"""Create the flat integration archive expected by HACS."""

import zipfile
from pathlib import Path

root = Path("custom_components/callbridge")
with zipfile.ZipFile("callbridge.zip", "w", compression=zipfile.ZIP_DEFLATED) as archive:
    for path in sorted(root.rglob("*")):
        if path.is_file() and not any(s.startswith((".", "__pycache__")) for s in path.parts):
            archive.write(path, path.relative_to(root))
with zipfile.ZipFile("callbridge.zip") as archive:
    assert archive.testzip() is None
    assert {"manifest.json", "__init__.py", "frontend/panel.js", "frontend/voice.js"} <= set(
        archive.namelist()
    )
