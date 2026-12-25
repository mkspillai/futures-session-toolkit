"""Build the dependency-free, standalone offline HTML app."""
from pathlib import Path

root = Path(__file__).parent
core = (root / "core.js").read_text(encoding="utf-8")
analytics = (root / "analytics.js").read_text(encoding="utf-8")
template = (root / "app.html").read_text(encoding="utf-8")

for name, source in (("core.js", core), ("analytics.js", analytics)):
    assert "</script" not in source.lower(), f"{name} contains closing script tag"
    assert "/* CORE_INSERT */" not in source and "/* ANALYTICS_INSERT */" not in source

assert template.count("/* CORE_INSERT */") == 1
assert template.count("/* ANALYTICS_INSERT */") == 1

built = template.replace("/* CORE_INSERT */", core).replace("/* ANALYTICS_INSERT */", analytics)
(root / "index.html").write_text(built, encoding="utf-8")
