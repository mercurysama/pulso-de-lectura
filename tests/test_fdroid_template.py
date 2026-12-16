import hashlib
import importlib.util
from io import BytesIO
from pathlib import Path
import unittest
from unittest.mock import patch
from zipfile import ZipFile

spec = importlib.util.spec_from_file_location(
    "android_template", Path(__file__).resolve().parents[1]/"tools/android_template.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class FdroidTemplateTest(unittest.TestCase):
    @staticmethod
    def archive(gradle):
        data = BytesIO()
        with ZipFile(data,"w") as z:
            z.writestr("body/android/app/src/main/AndroidManifest.xml","<manifest>\n        </activity>\n</manifest>")
            z.writestr("body/android/app/src/main/kotlin/org/MainActivity.kt","original")
            z.writestr("body/android/app/build.gradle.kts", gradle)
        return data.getvalue()

    def test_preflight_only_changes_gradle_and_keeps_native_overlays(self):
        base = self.archive("plugins {}\nandroid {\n}\n")
        normal, prep = BytesIO(), BytesIO()
        with patch.object(module,"FLET_TEMPLATE_SHA256",hashlib.sha256(base).hexdigest()):
            module.overlay(base,normal,b"pulso")
            module.overlay(base,prep,b"pulso",fdroid_preflight=True)
        with ZipFile(normal) as a, ZipFile(prep) as b:
            differences = [n for n in a.namelist() if a.read(n)!=b.read(n)]
            gradle = "body/android/app/build.gradle.kts"
            self.assertEqual(differences,[gradle])
            self.assertIn(b"includeInApk = false",b.read(gradle))
            self.assertIn(b"includeInBundle = false",b.read(gradle))
            self.assertNotIn(b"dependenciesInfo",a.read(gradle))
            self.assertIn(b"application/epub+zip",b.read("body/android/app/src/main/AndroidManifest.xml"))

    def test_preflight_rejects_unexpected_gradle_shape(self):
        base = self.archive("unexpected")
        with patch.object(module,"FLET_TEMPLATE_SHA256",hashlib.sha256(base).hexdigest()):
            with self.assertRaisesRegex(ValueError,"Gradle"):
                module.overlay(base,BytesIO(),b"pulso",fdroid_preflight=True)
