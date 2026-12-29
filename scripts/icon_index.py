"""Generate the Android action icon index from the panel's pinned MDI catalog."""

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "android/app/src/main"
CATALOG = ROOT / "frontend/node_modules/@mdi/svg"
# Unmodified materialdesignicons-webfont.ttf from @mdi/font 7.4.47.
FONT_SHA256 = "61e8aba5a4e981fe22cf7c8e8bcdbea00476e75c62c37f01bf7ee33361d68428"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    version = json.loads((CATALOG / "package.json").read_text())["version"]
    font = (APP / "res/font/mdi.ttf").read_bytes()
    if version != "7.4.47" or hashlib.sha256(font).hexdigest() != FONT_SHA256:
        raise SystemExit("Check the icon font and panel catalog versions together.")
    icons = json.loads((CATALOG / "meta.json").read_text())
    names = {icon["name"]: icon["codepoint"] for icon in icons}
    # Keep only aliases that identify one glyph. Canonical names always win.
    aliases: dict[str, set[str]] = {}
    for icon in icons:
        for alias in icon["aliases"]:
            aliases.setdefault(alias, set()).add(icon["codepoint"])
    for alias, choices in aliases.items():
        if len(choices) == 1:
            names.setdefault(alias, next(iter(choices)))
    index = "".join(f"{key}={value}\n" for key, value in sorted(names.items()))
    target = APP / "assets/mdi.properties"
    if args.check:
        if target.read_text() != index:
            raise SystemExit("Run python3 scripts/icon_index.py to update the Android icon index.")
    else:
        target.write_text(index)
    print(f"Verified {len(icons)} icons and {len(names) - len(icons)} aliases.")


if __name__ == "__main__":
    main()
