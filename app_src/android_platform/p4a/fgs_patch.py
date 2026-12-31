from pathlib import Path


package = "io.github.fector101.melo"
FOREGROUND_SERVICE_NAME = f"{package}.ServiceMeloplayer"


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

def patch_service_tag(toolchain):
    """Patch the dist Java sources immediately before Gradle compiles them."""

    manifest_path = Path(toolchain._dist.dist_dir) / "src" / "main" / "AndroidManifest.xml"
    _inject_stop_with_task(manifest_path)
    print(f"Patched Service tag so swipe away doesn't close it")
