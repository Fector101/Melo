# For In-App Updater
# hook.py for FileProvider and security config

from pathlib import Path
import sys

# p4a loads hook.py with importlib.util.spec_from_file_location(), which does not
# put this directory on sys.path. Add it so the sibling module is importable.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import presplash_patch  # noqa: E402


package = "io.github.fector101.melo"

FILE_PROVIDER = f"""
<provider
    android:name="androidx.core.content.FileProvider"
    android:authorities="{package}.fileprovider"
    android:exported="false"
    android:grantUriPermissions="true">
    <meta-data
        android:name="android.support.FILE_PROVIDER_PATHS"
        android:resource="@xml/file_paths" />
</provider>
"""

NETWORK_SECURITY_CONFIG = Path(__file__).resolve().parent.parent / "res" / "xml" / "network_security_config.xml"
NETWORK_SECURITY_ATTRIBUTE = 'android:networkSecurityConfig="@xml/network_security_config"'

FOREGROUND_SERVICE_NAME = f"{package}.ServiceMyplayer"


def _inject_file_provider(manifest_path):
    manifest_path = Path(manifest_path)
    content = manifest_path.read_text(encoding="utf-8")

    if 'android:name="androidx.core.content.FileProvider"' not in content:
        content = content.replace("</application>", FILE_PROVIDER + "\n</application>")
    else:
        print(f"FileProvider already present in {manifest_path}")
    manifest_path.write_text(content, encoding="utf-8")


def _inject_network_xml_for_tests(manifest_path):
    manifest_path = Path(manifest_path)
    content = manifest_path.read_text(encoding="utf-8")

    if NETWORK_SECURITY_CONFIG.exists():
        content = content.replace("<application", "<application " + NETWORK_SECURITY_ATTRIBUTE)
        print(f"Enabled {NETWORK_SECURITY_CONFIG} for local HTTP testing")
    else:
        print("No network security config; keeping cleartext HTTP disabled")

    manifest_path.write_text(content, encoding="utf-8")


def _inject_stop_with_task(manifest_path):
    """Keep Melo's media foreground service alive when its task is removed.

    p4a generates the <service /> tag from its SDL3 manifest template. Patching
    the dist copy here mirrors what android_widgets.maker's
    inject_foreground_service_types did before p4a learned how to set service
    types itself. stopWithTask already defaults to false; spelling it out makes
    the intent explicit and stops a template or dependency change from silently
    opting in to true.
    """
    manifest_path = Path(manifest_path)
    content = manifest_path.read_text(encoding="utf-8")

    target = f'android:name="{FOREGROUND_SERVICE_NAME}"'
    start = content.find(target)
    if start == -1:
        raise RuntimeError(
            f"Could not find {FOREGROUND_SERVICE_NAME} in {manifest_path}. "
            "Refusing to build: update the p4a hook to match the new manifest."
        )

    end = content.find("/>", start)
    if end == -1:
        raise RuntimeError(
            f"Found {FOREGROUND_SERVICE_NAME} in {manifest_path} but no '/>' "
            "closing tag. Refusing to build: update the p4a hook to match the "
            "new manifest."
        )

    segment = content[start:end]
    if 'android:stopWithTask="false"' in segment:
        print(f"{FOREGROUND_SERVICE_NAME} already has android:stopWithTask=false")
        return

    if 'android:stopWithTask="true"' in segment:
        patched = (
            content[:start]
            + segment.replace('android:stopWithTask="true"',
                              'android:stopWithTask="false"')
            + content[end:]
        )
    else:
        patched = content[:end] + ' android:stopWithTask="false"' + content[end:]

    manifest_path.write_text(patched, encoding="utf-8")
    print(f"Added android:stopWithTask=false to {FOREGROUND_SERVICE_NAME}")


def before_apk_build(toolchain):
    """Patch the dist Java sources immediately before Gradle compiles them."""
    presplash_patch.patch_presplash(toolchain)


def after_apk_build(toolchain):
    """p4a calls this in the dist directory, before Gradle assembles the APK."""
    print("\n\n------------------")
    
    manifest_path = Path(toolchain._dist.dist_dir) / "src" / "main" / "AndroidManifest.xml"
    _inject_file_provider(manifest_path)
    _inject_network_xml_for_tests(manifest_path)
    _inject_stop_with_task(manifest_path)
    print(f"content: {manifest_path.read_text(encoding='utf-8')}")
    
    print("-----------------\n")



#PACKAGE_RE = re.compile(r'\bpackage="([^"]+)"')
#NAMESPACE_RE = re.compile(r"^\s*namespace\s+['\"]([^'\"]+)['\"]", re.MULTILINE)
#APPLICATION_ID_RE = re.compile(r"^\s*applicationId\s+['\"]([^'\"]+)['\"]", re.MULTILINE)
#APPLICATION_RE = re.compile(r"<application\b")



#def _find_package(manifest_path, content):
   # """The app's package id.

 #   Older p4a templates put it in the manifest's ``package`` attribute. AGP 8
  #  (p4a with Gradle 8.11) forbids that attribute and moves it to the
   # ``namespace`` in the dist's ``build.gradle``; ``applicationId`` wins if a
    #template ever sets one.
  #  """
   # match = PACKAGE_RE.search(content)
  #  if match is not None:
 #       return match.group(1)

    # <dist>/src/main/AndroidManifest.xml -> <dist>
#    dist_dir = manifest_path.parents[2]
 #   gradle_path = dist_dir / "build.gradle"
  #  if gradle_path.exists():
      #  gradle = gradle_path.read_text(encoding="utf-8")
     #   for pattern in (APPLICATION_ID_RE, NAMESPACE_RE):
   #         match = pattern.search(gradle)
    #        if match is not None:
#                return match.group(1)
  #  return None


# <?xml version="1.0" encoding="utf-8"?>
# <network-security-config>
#     <domain-config cleartextTrafficPermitted="true">
#         <domain>127.0.0.1</domain>
#     </domain-config>
# </network-security-config>


# <?xml version="1.0" encoding="utf-8"?>
# <!--
#   Dev-only: lets the app reach a laptop-hosted release server over plain HTTP.
#   This file is gitignored on purpose. app_src/android/p4a/hook.py only injects
#   android:networkSecurityConfig when it exists, so CI and release builds that
#   check out a clean tree ship no cleartext allowance at all.
# -->
# <network-security-config>
#     <base-config cleartextTrafficPermitted="true" />
# </network-security-config>