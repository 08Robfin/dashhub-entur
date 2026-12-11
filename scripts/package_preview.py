"""Build an untagged preview ZIP for DashHub's unreleased remote-search feature."""
import ast
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
FILES = ["plugin.py", "dashhub.json", "widget.js", "routes.js", "widget.css", "README.md", "LICENSE", "logo.svg",
         *[str(path.relative_to(ROOT)).replace("\\", "/") for path in sorted((ROOT / "locales").glob("*.json"))],
         "stop-catalog.json.gz", "line-catalog.json.gz", "stop-localities.json.gz", "stop-catalog-source.json",
         "scripts/build_stop_catalog.py", "scripts/build_stop_localities.py",
         "docs/screenshots/nest-hub-dark.jpg", "docs/screenshots/nest-hub-light.jpg",
         "docs/screenshots/phone-dark.jpg", "docs/screenshots/phone-light.jpg"]
assert json.loads((ROOT / "dashhub.json").read_text(encoding="utf-8"))["id"] == "entur"
ast.parse((ROOT / "plugin.py").read_text(encoding="utf-8"))
target = ROOT / "dist/entur-native-search-preview.zip"
target.parent.mkdir(exist_ok=True)
with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
    for name in FILES:
        archive.write(ROOT / name, "entur/" + name)
with zipfile.ZipFile(target) as archive:
    assert archive.testzip() is None
    assert sorted(archive.namelist()) == sorted("entur/" + name for name in FILES)
print(f"Preview ZIP: {target} ({target.stat().st_size:,} bytes)")
print("Requires a DashHub build containing remote server-side search. Do not publish a release tag yet.")
