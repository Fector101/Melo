# Melo
**A fast, lightweight music player for Android, built with Python.**

[![Release](https://github.com/Fector101/Melo/actions/workflows/android-release.yml/badge.svg)](https://github.com/Fector101/Melo/actions/workflows/android-release.yml)
[![Debug APK](https://github.com/Fector101/Melo/actions/workflows/android-debug.yml/badge.svg)](https://github.com/Fector101/Melo/actions/workflows/android-debug.yml)
[![Downloads](https://img.shields.io/github/downloads/Fector101/Melo/total?style=flat)](https://github.com/Fector101/Melo/releases)
[![GitHub release](https://img.shields.io/github/v/release/Fector101/Melo?style=flat)](https://github.com/Fector101/Melo/releases/latest)

**[Download APK](https://github.com/Fector101/Melo/releases/latest/download/melo-v0.0.2-universal.apk)**

---

## Features

- Plays music in the background and provides a **notification** to control the music.
- Provides a list of all the music files in your device in about a **second**.
- Provides a simple yet **beautiful UI** to play music.
- **In-App updates** to easily keep the app up to date.

## Screenshots:

*All screenshots are low resolution for faster loading*

| Library Screen                                                      | Media Notification                                       |
| ---------------------------------------------------------------- | -------------------------------------------------------- |
| ![library-ui](/.github/library-ui.jpg) | ![media-notification](.github/media-notification.jpg) |

---

## Permissions

Melo only requests the permissions necessary to access music files and display playback notifications.

| Permission | Purpose |
|---|---|
| `READ_MEDIA_AUDIO` | Access music files on on Android 13+. |
| `READ_EXTERNAL_STORAGE` | Access music files on Android 12 and below. |
| `POST_NOTIFICATIONS` | Display playback notifications. |

## Built With

- **Python**: The primary language for Melo's application logic and data models.
- [**Kivy**](https://github.com/kivy/kivy): Provides the user interface, including interactive screens, reusable widgets, responsive layouts and **Android** platform integration.
- [**Android Notify**](https://github.com/Fector101/android_notify): Simplifies creating and controlling media notifications **without** writing any **Java**.


## Community

> [!NOTE]
> Melo is still in its early stages and may contain bugs.

Found a bug or have an idea for improvement?

- [Report an issue](https://github.com/Fector101/Melo/issues)
- [Submit a pull request](https://github.com/Fector101/Melo/pulls)

Contributions and feedback are welcome!