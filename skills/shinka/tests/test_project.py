import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import SCRIPTS, make_booth, tmpdir  # noqa: E402

sys.path.insert(0, SCRIPTS)
import shinka_project  # noqa: E402


class ProjectConfig(unittest.TestCase):
    def test_template_parses_and_names_every_section(self):
        with open(shinka_project.TEMPLATE) as f:
            cfg = shinka_project.parse(f.read())
        for section in ("project", "proposer", "verdict", "sweep", "repin"):
            self.assertIn(section, cfg)

    def test_find_walks_up_from_a_subfolder(self):
        booth = make_booth(tmpdir(self))
        p = shinka_project.load(start=os.path.join(booth, "runs", "w2"), env={})
        self.assertEqual(p.booth, booth)
        self.assertEqual(p.cfg["project"]["pin"], "aaaa1111")
        self.assertEqual(p.path("runs/w2"), os.path.join(booth, "runs", "w2"))

    def test_env_wins_over_the_start_folder(self):
        root = tmpdir(self)
        a, b = make_booth(root, name="a"), make_booth(root, name="b")
        p = shinka_project.load(start=a, env={"SHINKA_PROJECT": os.path.join(b, ".shinka", "PROJECT.md")})
        self.assertEqual(p.booth, b)

    def test_missing_project_is_an_error_naming_the_template(self):
        with self.assertRaises(shinka_project.ProjectError) as e:
            shinka_project.load(start=tmpdir(self), env={})
        self.assertIn("PROJECT.template.md", str(e.exception))

    def test_a_file_without_a_toml_block_is_an_error(self):
        with self.assertRaises(shinka_project.ProjectError):
            shinka_project.parse("# facts\n\nno block here\n")


if __name__ == "__main__":
    unittest.main()
