"""Dependency-free checks for the generated policy and direct CI action pins."""
import base64
import hashlib
import re
import unittest
from pathlib import Path
from html.parser import HTMLParser

DIARY = Path(__file__).resolve().parent
ROOT = DIARY.parents[1]


class Document(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.scripts = []
        self.policy = None
        self.current = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta" and attrs.get("http-equiv", "").lower() == "content-security-policy":
            if self.policy is not None:
                raise AssertionError("Duplicate CSP")
            self.policy = attrs["content"]
        if tag == "script":
            assert self.policy is not None, "Policy must precede scripts"
            assert set(attrs) == {"id"}, "Only known inline scripts allowed"
            self.current = [attrs["id"], ""]
            self.scripts.append(self.current)

    def handle_data(self, data):
        if self.current is not None:
            self.current[1] += data

    def handle_endtag(self, tag):
        if tag == "script":
            self.current = None


class SecurityTests(unittest.TestCase):
    def test_script_policy_matches_exact_embedded_code(self):
        doc = Document()
        doc.feed((DIARY / "index.html").read_text(encoding="utf-8"))
        self.assertEqual([name for name, _ in doc.scripts], ["core", "analytics", "ui"])
        directives = dict(part.strip().split(maxsplit=1) for part in doc.policy.split(";") if part.strip())
        expected = {
            "'sha256-" + base64.b64encode(hashlib.sha256(script.encode()).digest()).decode() + "'"
            for _, script in doc.scripts
        }
        self.assertEqual(set(directives["script-src"].split()), expected)
        for name in ("default-src", "script-src-attr", "object-src", "worker-src", "connect-src", "base-uri", "form-action"):
            self.assertEqual(directives[name], "'none'")

    def test_direct_workflow_actions_are_pinned(self):
        workflows = list((ROOT / ".github" / "workflows").glob("*.yml"))
        self.assertTrue(workflows)
        for path in workflows:
            source = path.read_text(encoding="utf-8")
            refs = re.findall(r"^\s*(?:-\s*)?uses:\s*(\S+)", source, re.M)
            self.assertTrue(refs, path.name)
            for ref in refs:
                self.assertRegex(ref, r"^[\w.-]+/[\w./-]+@[0-9a-f]{40}$", path.name)
            self.assertEqual(source.count("uses: actions/checkout@"), source.count("persist-credentials: false"), path.name)


if __name__ == "__main__":
    unittest.main(verbosity=2)
