"""test_ci_templates.py — every CI template, rendered with every shipped profile and one awkward profile, stays valid YAML
and keeps each command verbatim. Standard library only; PyYAML is used on top when the machine has it."""
import json
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest

KIT = pathlib.Path(__file__).resolve().parents[2]
TEMPLATES = ["github/workflows/team-ci.yml", "github/workflows/team-feature.yml", "gitlab/.gitlab-ci.yml"]
AWKWARD = {
    "cmd": {"lint": "tool --msg 'a: b' # note", "typecheck": "", "test": "cd ../.. && tool \"x: y\"", "build": "- odd"},
    "ci": {"provider": "github", "runner": "", "setup": ["tool one: two", "tool 'three' # four", "tool five"]},
}


def profiles():
    out = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted((KIT / "profiles").glob("*.json"))}
    out["awkward"] = AWKWARD
    return out


def render(template, profile):
    with tempfile.TemporaryDirectory() as d:
        team = pathlib.Path(d, ".team")
        team.mkdir()
        (team / "profile.json").write_text(json.dumps(profile), encoding="utf-8")
        return subprocess.run(
            [sys.executable, "-I", str(KIT / "scripts/render.py"), "--root", d,
             "--template", str(KIT / "templates/project" / template)],
            check=True, capture_output=True, text=True).stdout


def split_blocks(text):
    """→ (lines outside block scalars, stripped lines inside `|` block scalars)."""
    outside, inside, block = [], [], None
    for line in text.splitlines():
        indent = len(line) - len(line.lstrip())
        if block is not None and (not line.strip() or indent > block):
            inside.append(line.strip())
            continue
        block = None
        outside.append(line)
        if re.search(r"(^|[\s-])[|>]-?$", line):
            block = indent
    return outside, inside


class CiTemplates(unittest.TestCase):
    def each(self):
        for name, profile in profiles().items():
            for template in TEMPLATES:
                with self.subTest(profile=name, template=template):
                    yield template, profile, render(template, profile)

    def test_structure(self):
        ok = re.compile(r"^\s*(#.*|(- )?[\w.\"$-]+:(\s.*)?|- .*)?$")
        for _, _, text in self.each():
            for line in split_blocks(text)[0]:
                self.assertRegex(line, ok)

    def test_no_placeholder_left(self):
        for _, _, text in self.each():
            self.assertNotRegex(text, r"(?<!\$)\{\{")

    def test_commands_verbatim_in_blocks(self):
        for template, profile, text in self.each():
            if template.endswith("team-feature.yml"):
                continue
            inside = split_blocks(text)[1]
            slots = ["lint", "typecheck", "test"] + (["build"] if "github" in template else [])
            for slot in slots:
                want = profile["cmd"].get(slot)
                if want:
                    self.assertIn(want, inside)
                else:
                    self.assertTrue(any(f"cmd.{slot} is not configured" in x for x in inside), f"{slot}: silent empty step")
            for command in profile["ci"]["setup"]:
                self.assertIn(command, inside)

    def test_feature_workflow_permissions(self):
        text = (KIT / "templates/project/github/workflows/team-feature.yml").read_text(encoding="utf-8")
        self.assertRegex(text, r"(?m)^  id-token: write\b")

    def test_yaml_parser(self):
        try:
            import yaml
        except ImportError:
            self.skipTest("PyYAML not installed; the structure tests above still ran")
        for _, _, text in self.each():
            yaml.safe_load(text)


if __name__ == "__main__":
    unittest.main()
