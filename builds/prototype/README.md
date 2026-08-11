# builds/prototype/

The product owners' **UI/UX reference build** goes here — one file, replaced
whenever a new one arrives.

Anything in this folder is the prototype, **whatever it is called**. That is the
point of the folder: the next reference build may be named
`Patrika_UIUX_v3_FINAL.apk` or anything else, and it still resolves correctly
with no filename convention to remember and nothing to configure.

It is a *different application* from the build under test
(`com.nivesh.patrikanews` vs `com.vserv.rajasthanpatrika`), so it is deliberately
excluded from the functional suite — a build dropped here can never become the
app the tests run against, however recent it is.

Replacing it: drop the new file in, delete the old one, and recapture the visual
baselines — that is the moment the reference legitimately moves:

```powershell
$env:APP_TARGET="prototype"; $env:VISUAL_MODE="baseline"
..\..\.venv\Scripts\python.exe -m pytest -m visual
```

An iOS prototype (`.ipa`) belongs here too, under the same rule; without one,
iOS visual baselines skip rather than silently comparing against Android's.

Binaries are gitignored — only this README is tracked, so the folder exists in a
fresh clone.
