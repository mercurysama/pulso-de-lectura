"""Add PDF/EPUB VIEW handlers to the official, pinned Flet Android build template."""
import argparse
import hashlib
from io import BytesIO
from pathlib import Path
import subprocess
from zipfile import ZipFile

FLET_TEMPLATE_URL = "https://github.com/flet-dev/flet/releases/download/v1.1.4/flet-build-template.zip"
FLET_TEMPLATE_SHA256 = "95b432e8408a0a279539c37c883cc602f9d6e856e0d2a768fb3ba5b53064de12"
MANIFEST_FILTER = """            <!-- Pulso: Books opened by an Android document provider. -->
            <meta-data android:name="flutter_deeplinking_enabled" android:value="false" />
            <intent-filter>
                <action android:name="android.intent.action.VIEW" />
                <category android:name="android.intent.category.DEFAULT" />
                <data android:scheme="content" />
                <data android:mimeType="application/pdf" />
                <data android:mimeType="application/epub+zip" />
            </intent-filter>
"""

LOCK_ACTIVITY = """        <activity android:name=".LockedReadingActivity" android:exported="false"
            android:excludeFromRecents="true" android:theme="@android:style/Theme.Material.NoActionBar" />
"""

def overlay(template, output, activity):
    if hashlib.sha256(template).hexdigest() != FLET_TEMPLATE_SHA256:
        raise ValueError("La plantilla Flet no coincide con la versión verificada.")
    count = 0
    with ZipFile(BytesIO(template)) as original, ZipFile(output, "w") as target:
        for entry in original.infolist():
            data = original.read(entry)
            path = entry.filename
            if path.endswith("/android/app/src/main/AndroidManifest.xml"):
                manifest = data.decode("utf-8")
                anchor = "        </activity>"
                if manifest.count(anchor) != 1:
                    raise ValueError("Cambió la estructura del manifiesto Flet.")
                manifest = manifest.replace("    <application", '    <uses-permission android:name="android.permission.VIBRATE" />\n    <application', 1)
                data = manifest.replace(anchor, MANIFEST_FILTER + anchor + "\n" + LOCK_ACTIVITY).encode("utf-8")
                count += 1
            elif "/android/app/src/main/kotlin/" in path and path.endswith("/MainActivity.kt"):
                data = activity
                count += 1
            target.writestr(entry, data)
    if count != 2:
        raise ValueError("No quedaron aplicados ambos cambios en la plantilla Android.")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", type=Path, help="ZIP oficial ya descargado")
    parser.add_argument("--out", type=Path, default=Path("build/pulso-flet-template.zip"))
    args = parser.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    temp = args.out.with_suffix(".tmp")
    try:
        if args.base:
            data = args.base.read_bytes()
        else:
            data = subprocess.check_output(["curl", "--fail", "--silent", "--show-error", "--location", FLET_TEMPLATE_URL])
        activity = Path(__file__).resolve().parent.parent / "android_overlay/MainActivity.kt"
        overlay(data, temp, activity.read_bytes())
        temp.replace(args.out)
    finally:
        temp.unlink(missing_ok=True)

if __name__ == "__main__":
    main()
