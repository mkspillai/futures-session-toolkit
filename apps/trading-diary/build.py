"""Build the dependency-free, standalone offline HTML app with a hash CSP."""
import base64
import hashlib
import re
from pathlib import Path

root = Path(__file__).parent
core = (root / "core.js").read_text(encoding="utf-8")
analytics = (root / "analytics.js").read_text(encoding="utf-8")
template = (root / "app.html").read_text(encoding="utf-8")

for name, source in (("core.js", core), ("analytics.js", analytics)):
    if "</script" in source.lower():
        raise ValueError(f"{name} contains a closing script tag")
    if any(marker in source for marker in ("/* CORE_INSERT */", "/* ANALYTICS_INSERT */", "__SCRIPT_HASHES__")):
        raise ValueError(f"{name} contains a build marker")

for marker in ("/* CORE_INSERT */", "/* ANALYTICS_INSERT */", "__SCRIPT_HASHES__"):
    if template.count(marker) != 1:
        raise ValueError(f"Expected one template marker: {marker}")

built = template.replace("/* CORE_INSERT */", core).replace("/* ANALYTICS_INSERT */", analytics)
# Hash exactly the UTF-8 text of the three reviewed inline script blocks,
# including their whitespace. Fail closed if the template structure changes.
scripts = re.findall(r'<script\b([^>]*)>(.*?)</script\s*>', built, re.I | re.S)
if [attrs for attrs, _ in scripts] != [' id="core"', ' id="analytics"', ' id="ui"']:
    raise ValueError("Unexpected script elements; review the CSP build")
hashes = [
    "'sha256-" + base64.b64encode(hashlib.sha256(source.encode("utf-8")).digest()).decode("ascii") + "'"
    for _, source in scripts
]
built = built.replace("__SCRIPT_HASHES__", " ".join(hashes))
# Write LF consistently: HTML parsing normalizes line endings before hashing.
(root / "index.html").write_bytes(built.encode("utf-8"))
