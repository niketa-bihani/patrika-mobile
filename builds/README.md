# builds/

Drop dev `.apk` files here. The mobile suite runs against the **newest** `.apk`
in this folder when `ANDROID_APP_PATH` is blank — its package and launch
activity are read from the APK, so a dev/staging applicationId works as-is.

Fetch the latest from a Diawi link:

```powershell
..\.venv\Scripts\python.exe scripts\fetch_diawi.py <diawi-link> [--password <pw>]
```

Binaries here are gitignored — only this README is tracked.
