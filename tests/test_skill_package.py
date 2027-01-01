import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "dm-sticker-layout"
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")


class SkillPackageTest(unittest.TestCase):
    def test_relative_links_and_anchors_resolve(self):
        for document in [ROOT / "README.md", *SKILL.rglob("*.md"), *(ROOT / "docs").glob("*.md")]:
            for link in LINK.findall(document.read_text(encoding="utf-8")):
                if link.startswith(("http:", "https:", "mailto:")):
                    continue
                path, _, anchor = link.partition("#")
                target = (document.parent / path).resolve() if path else document
                with self.subTest(document=document.name, link=link):
                    self.assertTrue(target.exists())
                    if anchor and target.suffix == ".md":
                        self.assertIn(anchor, anchors(target))

    def test_every_reference_is_linked_from_skill(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        for reference in (SKILL / "references").glob("*.md"):
            self.assertIn(f"(references/{reference.name}", text)

    def test_evals_are_complete(self):
        data = read(SKILL / "evals" / "evals.json")
        self.assertEqual(data["skill_name"], SKILL.name)
        self.assertGreaterEqual(len(data["evals"]), 3)
        for case in data["evals"]:
            self.assertTrue(case["prompt"] and case["expected_output"] and case["assertions"])
            for name in case["files"]:
                self.assertTrue((SKILL / name).is_file(), name)

    def test_trigger_queries_are_balanced(self):
        queries = read(SKILL / "evals" / "trigger-queries.json")
        positives = sum(query["should_trigger"] for query in queries)
        self.assertGreaterEqual(positives, 8)
        self.assertGreaterEqual(len(queries) - positives, 8)

    def test_plugin_manifests_agree(self):
        plugin = read(ROOT / ".claude-plugin" / "plugin.json")
        entry, = read(ROOT / ".claude-plugin" / "marketplace.json")["plugins"]
        self.assertEqual(plugin["name"], SKILL.name)
        for field in ("name", "description"):
            self.assertEqual(plugin[field], entry[field])


def anchors(path):
    headings = re.findall(r"^#+ (.+)$", path.read_text(encoding="utf-8"), re.MULTILINE)
    return {re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-") for heading in headings}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
