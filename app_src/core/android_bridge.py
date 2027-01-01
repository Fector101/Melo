"""Guarded access to the Android/JVM APIs the app needs.

``jnius`` only exists inside an Android build, so it is imported lazily and
every helper degrades to a no-op off Android. That keeps the repositories
importable on the desktop (and in the test suite).
"""

import logging

from android_notify.config import on_android_platform

logger = logging.getLogger("melo.android")

autoclass = None

if on_android_platform():
    from jnius import autoclass


_retriever_class = None
# using _retriever_loaded var beat this issues
# - "has it been loaded yet" and "did MediaMetadataRetriever try to load and failed".
# so as not to try multiple times needlessly
_retriever_loaded = False


def get_media_metadata_retriever():
    """The ``MediaMetadataRetriever`` class, or ``None`` off Android.

    The class is looked up once and cached: ``autoclass`` walks the JNI
    class loader, which is not free.
    """
    global _retriever_class, _retriever_loaded

    if _retriever_loaded:
        return _retriever_class

    if autoclass is None:
        _retriever_loaded = True
        return None

    # Load first, then publish. Multiple threads may race to load on first
    # use, but that is harmless; publishing before load would expose a None
    # class and cause artwork misses.
    try:
        cls = autoclass("android.media.MediaMetadataRetriever")
    except Exception as error:  # pragma: no cover - Android only
        logger.warning("no MediaMetadataRetriever: %s", error)
        cls = None

    _retriever_class = cls
    _retriever_loaded = True
    return _retriever_class


