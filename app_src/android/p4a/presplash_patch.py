"""Build-time patch for Melo's first-launch-aware animated presplash.

Kept in its own module so hook.py can import it: p4a only loads the single file
named by ``p4a.hook``. The Java snippets below are exact-match patches and must
not be reformatted.
"""

from pathlib import Path

# --- Animated presplash ---------------------------------------------------
# buildozer's presplash.filename is a static-image hook: p4a copies it to
# res/drawable/presplash.jpg and PythonActivity decodes it with
# BitmapFactory.decodeStream() into an ImageView. That file is now the plain
# default image (p4a's kivy-presplash.jpg), not the GIF. The GIF lives only at
# res/drawable-nodpi/kivy_loading.gif and is decoded here with
# ImageDecoder/AnimatedImageDrawable on API 28+; every static path shows the
# default image instead of a GIF frame.
#
# An install or update changes PackageInfo.lastUpdateTime. Until the splash has
# been removed once for that install time, the animated branch is skipped and
# the static default image is shown: the first cold start is slower and would
# otherwise loop the GIF for several seconds. The 5000 ms p4a timer is left
# intact and remains the sole remover.
PRESPLASH_MARKER = "Presplash: animated (already launched)"
OLD_PRESPLASH_MARKER = "Animated presplash started"

PRESPLASH_HELPERS_ANCHOR = "    protected Timer loadingScreenRemovalTimer = null;"

PRESPLASH_HELPERS = """
    // --- First-launch-aware presplash -------------------------------------
    private static final String PRESPLASH_PREFS = "melo.presplash";
    private static final String PRESPLASH_INSTALLED_AT = "installed_at";

    private long presplashInstallTime() {
        try {
            return getPackageManager()
                    .getPackageInfo(getPackageName(), 0)
                    .lastUpdateTime;
        } catch (android.content.pm.PackageManager.NameNotFoundException e) {
            return -1L;
        }
    }

    private boolean presplashAlreadyLaunched() {
        android.content.SharedPreferences prefs =
                getSharedPreferences(PRESPLASH_PREFS, android.content.Context.MODE_PRIVATE);
        long current = presplashInstallTime();
        return current != -1L && prefs.getLong(PRESPLASH_INSTALLED_AT, -1L) == current;
    }

    private void markPresplashLaunched() {
        long current = presplashInstallTime();
        if (current == -1L) {
            return;
        }
        getSharedPreferences(PRESPLASH_PREFS, android.content.Context.MODE_PRIVATE)
                .edit()
                .putLong(PRESPLASH_INSTALLED_AT, current)
                .apply();
    }
"""

STATIC_PRESPLASH_BLOCK = """        // no lottie asset, try to load the static image then
        int presplashId = this.resourceManager.getIdentifier("presplash", "drawable");
        InputStream is = this.getResources().openRawResource(presplashId);
        Bitmap bitmap = null;
        try {
            bitmap = BitmapFactory.decodeStream(is);
        } finally {
            try {
                is.close();
            } catch (IOException e) {
            }
            ;
        }

        mImageView = new ImageView(this);
        mImageView.setImageBitmap(bitmap);
        setBackgroundColor(mImageView);

        mImageView.setLayoutParams(
                new ViewGroup.LayoutParams(
                        ViewGroup.LayoutParams.FILL_PARENT, ViewGroup.LayoutParams.FILL_PARENT));
        mImageView.setScaleType(ImageView.ScaleType.FIT_CENTER);
        return mImageView;
"""

OLD_ANIMATED_PRESPLASH_BLOCK = """        // no lottie asset: use the animated GIF on API 28+, else the static image.
        int animatedPresplashId =
                getResources().getIdentifier("kivy_loading", "drawable", getPackageName());
        if (android.os.Build.VERSION.SDK_INT >= 28 && animatedPresplashId != 0) {
            try {
                android.graphics.ImageDecoder.Source source =
                        android.graphics.ImageDecoder.createSource(
                                getResources(), animatedPresplashId);
                android.graphics.drawable.Drawable drawable =
                        android.graphics.ImageDecoder.decodeDrawable(source);
                if (drawable instanceof android.graphics.drawable.AnimatedImageDrawable) {
                    android.graphics.drawable.AnimatedImageDrawable animation =
                            (android.graphics.drawable.AnimatedImageDrawable) drawable;
                    animation.setRepeatCount(
                            android.graphics.drawable.AnimatedImageDrawable.REPEAT_INFINITE);
                    animation.start();
                }
                mImageView = new ImageView(this);
                mImageView.setImageDrawable(drawable);
                Log.v(TAG, "Animated presplash started");
                setBackgroundColor(mImageView);
                mImageView.setLayoutParams(
                        new ViewGroup.LayoutParams(
                                ViewGroup.LayoutParams.FILL_PARENT,
                                ViewGroup.LayoutParams.FILL_PARENT));
                mImageView.setScaleType(ImageView.ScaleType.FIT_CENTER);
                return mImageView;
            } catch (Exception e) {
                Log.w(TAG, "Animated presplash failed; using static image", e);
            }
        }

        // Static fallback (also the path on API < 28).
        int presplashId = this.resourceManager.getIdentifier("presplash", "drawable");
        InputStream is = this.getResources().openRawResource(presplashId);
        Bitmap bitmap = null;
        try {
            bitmap = BitmapFactory.decodeStream(is);
        } finally {
            try {
                is.close();
            } catch (IOException e) {
            }
            ;
        }

        mImageView = new ImageView(this);
        mImageView.setImageBitmap(bitmap);
        setBackgroundColor(mImageView);

        mImageView.setLayoutParams(
                new ViewGroup.LayoutParams(
                        ViewGroup.LayoutParams.FILL_PARENT, ViewGroup.LayoutParams.FILL_PARENT));
        mImageView.setScaleType(ImageView.ScaleType.FIT_CENTER);
        return mImageView;
"""

ANIMATED_PRESPLASH_BLOCK = """        // no lottie asset: animate the GIF only after this install has been opened
        // once. The first cold start after install/update is slower and would loop
        // the GIF while waiting for the app, so show the static first frame there.
        int animatedPresplashId =
                getResources().getIdentifier("kivy_loading", "drawable", getPackageName());
        if (presplashAlreadyLaunched()
                && android.os.Build.VERSION.SDK_INT >= 28
                && animatedPresplashId != 0) {
            try {
                android.graphics.ImageDecoder.Source source =
                        android.graphics.ImageDecoder.createSource(
                                getResources(), animatedPresplashId);
                android.graphics.drawable.Drawable drawable =
                        android.graphics.ImageDecoder.decodeDrawable(source);
                if (drawable instanceof android.graphics.drawable.AnimatedImageDrawable) {
                    android.graphics.drawable.AnimatedImageDrawable animation =
                            (android.graphics.drawable.AnimatedImageDrawable) drawable;
                    animation.setRepeatCount(
                            android.graphics.drawable.AnimatedImageDrawable.REPEAT_INFINITE);
                    animation.start();
                }
                mImageView = new ImageView(this);
                mImageView.setImageDrawable(drawable);
                Log.v(TAG, "Presplash: animated (already launched)");
                setBackgroundColor(mImageView);
                mImageView.setLayoutParams(
                        new ViewGroup.LayoutParams(
                                ViewGroup.LayoutParams.FILL_PARENT,
                                ViewGroup.LayoutParams.FILL_PARENT));
                mImageView.setScaleType(ImageView.ScaleType.FIT_CENTER);
                return mImageView;
            } catch (Exception e) {
                Log.w(TAG, "Animated presplash failed; using static image", e);
            }
        } else {
            Log.v(TAG, "Presplash: static (first launch after install/update)");
        }

        // Static fallback (also the path on API < 28).
        int presplashId = this.resourceManager.getIdentifier("presplash", "drawable");
        InputStream is = this.getResources().openRawResource(presplashId);
        Bitmap bitmap = null;
        try {
            bitmap = BitmapFactory.decodeStream(is);
        } finally {
            try {
                is.close();
            } catch (IOException e) {
            }
            ;
        }

        mImageView = new ImageView(this);
        mImageView.setImageBitmap(bitmap);
        setBackgroundColor(mImageView);

        mImageView.setLayoutParams(
                new ViewGroup.LayoutParams(
                        ViewGroup.LayoutParams.FILL_PARENT, ViewGroup.LayoutParams.FILL_PARENT));
        mImageView.setScaleType(ImageView.ScaleType.FIT_CENTER);
        return mImageView;
"""

REMOVE_SCREEN_BLOCK = """    public void removeLoadingScreen() {
        runOnUiThread(
                new Runnable() {
                    public void run() {
                        View view = mLottieView != null ? mLottieView : mImageView;
"""

REMOVE_SCREEN_BLOCK_PATCHED = """    public void removeLoadingScreen() {
        runOnUiThread(
                new Runnable() {
                    public void run() {
                        markPresplashLaunched();
                        View view = mLottieView != null ? mLottieView : mImageView;
"""


def _count_or_fail(source, needle, expected, java_file, explanation):
    occurrences = source.count(needle)
    if occurrences != expected:
        raise RuntimeError(
            f"Expected {expected} occurrence(s) of {needle[:60]!r} in {java_file}, "
            f"found {occurrences}. Refusing to build: {explanation} Update the "
            "presplash patch constants in this hook to match the new p4a source."
        )


def _apply_presplash_patch(source, java_file, old_block, new_block, label):
    _count_or_fail(source, old_block, 1, java_file, f"cannot {label} the presplash patch.")
    _count_or_fail(
        source, PRESPLASH_HELPERS_ANCHOR, 1, java_file,
        "cannot insert the first-launch helpers.",
    )
    _count_or_fail(
        source, REMOVE_SCREEN_BLOCK, 1, java_file,
        "cannot mark the install as opened when the splash is removed.",
    )
    source = source.replace(old_block, new_block)
    source = source.replace(REMOVE_SCREEN_BLOCK, REMOVE_SCREEN_BLOCK_PATCHED)
    return source.replace(
        PRESPLASH_HELPERS_ANCHOR, PRESPLASH_HELPERS_ANCHOR + "\n" + PRESPLASH_HELPERS
    )


def patch_presplash(toolchain):
    """Patch the dist Java sources immediately before Gradle compiles them."""
    java_file = (
        Path(toolchain._dist.dist_dir)
        / "src" / "main" / "java" / "org" / "kivy" / "android" / "PythonActivity.java"
    )
    # .buildozer/android/platform/build-arm64-v8a_armeabi-v7a/dists/melo/src/main/java/org/kivy/android/PythonActivity.java
    # i'm watching this file with "Feeder App"
    # repo -> pythonforandroid/bootstraps/sdl3/build/src/main/java/org/kivy/android/PythonActivity.java
    source = java_file.read_text(encoding="utf-8")

    if PRESPLASH_MARKER in source:
        print(f"First-launch-aware presplash patch already present in {java_file}")
        return

    if OLD_PRESPLASH_MARKER in source:
        source = _apply_presplash_patch(
            source, java_file, OLD_ANIMATED_PRESPLASH_BLOCK, ANIMATED_PRESPLASH_BLOCK, "migrate"
        )
        java_file.write_text(source, encoding="utf-8")
        print(f"Migrated animated presplash patch in {java_file}")
        return

    source = _apply_presplash_patch(
        source, java_file, STATIC_PRESPLASH_BLOCK, ANIMATED_PRESPLASH_BLOCK, "apply"
    )
    java_file.write_text(source, encoding="utf-8")
    print(f"Patched first-launch-aware animated presplash into {java_file}")
