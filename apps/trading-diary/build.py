"""Build the dependency-free, standalone offline HTML app."""
from pathlib import Path
root = Path(__file__).parent
core = (root / "core.js").read_text(encoding="utf-8")
template = (root / "app.html").read_text(encoding="utf-8")
assert template.count("/* CORE_INSERT */") == 1
(root / "index.html").write_text(template.replace("/* CORE_INSERT */", core), encoding="utf-8")
