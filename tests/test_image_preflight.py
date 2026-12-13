import importlib.util
from pathlib import Path
import shutil
import tempfile
import unittest

spec = importlib.util.spec_from_file_location("preflight", Path(__file__).resolve().parents[1] / "tools/image_preflight.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

class RecipeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.recipe = Path(self.tmp.name) / "recipe"
        shutil.copytree(m.RECIPE, self.recipe, symlinks=True)

    def change(self, old, new):
        p = self.recipe / "mkosi.conf"
        p.write_text(p.read_text().replace(old, new))

    def test_valid(self):
        self.assertEqual(m.validate(self.recipe), [])
        self.assertEqual(m.digest(self.recipe), m.digest(m.RECIPE))

    def test_autologin(self):
        self.change("Autologin=no", "Autologin=yes")
        self.assertTrue(m.validate(self.recipe))

    def test_root_password(self):
        self.change("RootPassword=hashed:!", "RootPassword=password")
        self.assertTrue(m.validate(self.recipe))

    def test_ssh(self):
        self.change("Ssh=no", "Ssh=yes")
        self.assertTrue(m.validate(self.recipe))

    def test_extra_package(self):
        self.change("flatpak", "flatpak,openssh-server")
        self.assertTrue(m.validate(self.recipe))

    def test_unknown_config(self):
        self.change("Bootable=yes", "Bootable=yes\nSecureBoot=no")
        self.assertTrue(m.validate(self.recipe))

    def test_mask_removed(self):
        (self.recipe / (m.UNIT_DIR + "ssh.service")).unlink()
        self.assertTrue(m.validate(self.recipe))

    def test_symlink_escape(self):
        p = self.recipe / "mkosi.conf"
        p.unlink()
        p.symlink_to("/etc/passwd")
        self.assertTrue(m.validate(self.recipe))

    def test_injected_script(self):
        (self.recipe / "mkosi.postinst").write_text("#!/bin/sh\n")
        self.assertTrue(m.validate(self.recipe))

    def test_overlay_changed(self):
        p = self.recipe / "mkosi.extra/etc/sddm.conf.d/90-gc-development.conf"
        p.write_text("[Autologin]\nUser=root\n")
        self.assertTrue(m.validate(self.recipe))

if __name__ == "__main__":
    unittest.main()
