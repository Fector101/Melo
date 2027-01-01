from pathlib import Path


package = "io.github.fector101.melo"
FOREGROUND_SERVICE_NAME = f"{package}.ServiceMeloplayer"

TASK_REMOVED_MARKER = "TaskRemovedBridge.dispatch()"
TASK_REMOVED_BLOCK = """    @Override
    public void onTaskRemoved(android.content.Intent rootIntent) {
        try {
            org.melo.service.TaskRemovedBridge.dispatch();
        } catch (Throwable e) {
            android.util.Log.w("python-service", "onTaskRemoved dispatch failed", e);
        }
        super.onTaskRemoved(rootIntent);
    }
"""
TASK_REMOVED_ANCHORS = [
    """    @Override
    public void onDestroy() {""",
    """    @Override
    protected Intent getThisDefaultIntent(Context ctx, String pythonServiceArgument) {""",
    """    static public void stop(Context ctx) {""",
]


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


def _inject_task_removed_override(service_java_path):
    """Forward Android Service.onTaskRemoved() to the Python bridge."""
    service_java_path = Path(service_java_path)
    source = service_java_path.read_text(encoding="utf-8")

    if TASK_REMOVED_MARKER in source:
        print(f"onTaskRemoved bridge already present in {service_java_path}")
        return

    anchor = next((candidate for candidate in TASK_REMOVED_ANCHORS if candidate in source), None)
    if anchor is None:
        raise RuntimeError(
            f"Cannot inject onTaskRemoved into {service_java_path}: anchor not found. "
            "Refusing to build: update the p4a hook to match the new p4a source."
        )

    patched = source.replace(anchor, TASK_REMOVED_BLOCK + "\n" + anchor, 1)
    service_java_path.write_text(patched, encoding="utf-8")
    print(f"Injected onTaskRemoved bridge into {service_java_path}")


def patch_service_java(toolchain):
    """Patch generated service Java before Gradle compiles it."""
    service_java_path = (
        Path(toolchain._dist.dist_dir)
        / "src" / "main" / "java"
        / "io" / "github" / "fector101" / "melo"
        / "ServiceMeloplayer.java"
    )
    _inject_task_removed_override(service_java_path)


def patch_service_tag(toolchain):
    """Patch the dist manifest before Gradle assembles the APK."""
    manifest_path = Path(toolchain._dist.dist_dir) / "src" / "main" / "AndroidManifest.xml"
    _inject_stop_with_task(manifest_path)
    print("Patched Service tag so swipe away doesn't close it")

