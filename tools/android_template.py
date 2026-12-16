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

def overlay(template, output, activity, *, fdroid_preflight=False):
    if hashlib.sha256(template).hexdigest() != FLET_TEMPLATE_SHA256:
        raise ValueError("La plantilla Flet no coincide con la versión verificada.")
    count = 0
    gradle_edits = 0
    with ZipFile(BytesIO(template)) as original, ZipFile(output, "w") as target:
        for entry in original.infolist():
            data = original.read(entry)
            path = entry.filename
            if path.endswith("/android/app/src/main/AndroidManifest.xml"):
                manifest = data.decode("utf-8")
                anchor = "        </activity>"
                if manifest.count(anchor) != 1:
                    raise ValueError("Cambió la estructura del manifiesto Flet.")
                data = manifest.replace(anchor, MANIFEST_FILTER + anchor).encode("utf-8")
                count += 1
            elif "/android/app/src/main/kotlin/" in path and path.endswith("/MainActivity.kt"):
                data = activity
                count += 1
            elif fdroid_preflight and path.endswith("/android/app/build.gradle.kts"):
                gradle = data.decode("utf-8")
                anchor = "\nandroid {\n"
                if gradle.count(anchor) != 1 or "dependenciesInfo {" in gradle:
                    raise ValueError("Cambió la estructura de Gradle en la plantilla Flet.")
                # Official AGP opt-out for Google Play's encrypted dependency signing block.
                opt_out = "    dependenciesInfo {\n        includeInApk = false\n        includeInBundle = false\n    }\n"
                data = gradle.replace(anchor, anchor + opt_out).encode("utf-8")
                gradle_edits += 1
            target.writestr(entry, data)
    if fdroid_preflight and gradle_edits != 1:
        raise ValueError("No quedó aplicado el perfil de preparación de F-Droid.")
    if count != 2:
        raise ValueError("No quedaron aplicados ambos cambios en la plantilla Android.")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", type=Path, help="ZIP oficial ya descargado")
    parser.add_argument("--out", type=Path, default=Path("build/pulso-flet-template.zip"))
    parser.add_argument("--fdroid-preflight", action="store_true",
                        help="Desactiva los metadatos cifrados de dependencias de Google Play")
    args = parser.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    temp = args.out.with_suffix(".tmp")
    try:
        if args.base:
            data = args.base.read_bytes()
        else:
            data = subprocess.check_output(["curl", "--fail", "--silent", "--show-error", "--location", FLET_TEMPLATE_URL])
        activity = Path(__file__).resolve().parent.parent / "android_overlay/MainActivity.kt"
        overlay(data, temp, activity.read_bytes(), fdroid_preflight=args.fdroid_preflight)
        temp.replace(args.out)
    finally:
        temp.unlink(missing_ok=True)

if __name__ == "__main__":
    main()
