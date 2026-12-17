import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
BLENDER = shutil.which(os.environ.get("BLENDER", "blender"))
MARK = "BLENDER_IMAGE_ROLE_AUDIT "

@unittest.skipUnless(BLENDER, "requires Blender")
class AuditTest(unittest.TestCase):
    def run_audit(self, case, strict=False):
        with tempfile.TemporaryDirectory() as directory:
            blend = Path(directory) / "fixture.blend"
            setup = subprocess.run(
                [BLENDER,"-b","--factory-startup","--disable-autoexec","--python-exit-code","3",
                 "--python",str(ROOT/"tests/make_fixture.py"),"--",case,str(blend)],
                capture_output=True,text=True,timeout=60)
            self.assertTrue(blend.is_file(),setup.stdout+setup.stderr)
            launch = [BLENDER,"-b","--factory-startup","--disable-autoexec",str(blend),
                      "--python-exit-code","3","--python",str(ROOT/"blender_image_role_audit.py")]
            if strict:
                launch += ["--","--strict-tags"]
            p = subprocess.run(launch,capture_output=True,text=True,timeout=60)
            rows = [s[len(MARK):] for s in p.stdout.splitlines() if s.startswith(MARK)]
            self.assertEqual(len(rows),1,p.stdout+p.stderr)
            return p.returncode,json.loads(rows[0])

    def test_shared_across_materials_fails(self):
        rc, r = self.run_audit("mixed")
        self.assertEqual((rc,r["problem_images"],r["inspected_images"]),(1,1,1))
        image = r["images"][0]
        self.assertEqual(image["roles"],["alpha","color","data"])
        self.assertEqual({u["material"] for u in image["uses"]},{"01 Surface","02 Detail"})
        self.assertEqual({u["socket"] for u in image["uses"]},{"Base Color","Normal","Roughness"})

    def test_copied_datablock_passes_and_alpha_is_neutral(self):
        rc, r = self.run_audit("split",True)
        self.assertEqual((rc,r["problem_images"],r["inspected_images"]),(0,0,2))
        roles = {u["image"]:u["roles"] for u in r["images"]}
        self.assertEqual(roles,{"Independent Image":["data"],"Shared Pixels":["alpha","color"]})

    def test_wrong_tags_are_optional(self):
        for strict in (False,True):
            with self.subTest(strict=strict):
                rc,r = self.run_audit("wrong_tag",strict)
                self.assertEqual(rc,int(strict))
                self.assertEqual([x["tag_note"] for x in r["images"] if x["tag_note"]],
                                 ["expected_data_colorspace"])

    def test_unsupported_paths_are_visible(self):
        rc,r = self.run_audit("unresolved",True)
        self.assertEqual(rc,0)
        self.assertTrue(any(q.get("socket")=="Emission Color" and
                            q["reason"]=="unsupported_texture_path" for q in r["unresolved_paths"]))
