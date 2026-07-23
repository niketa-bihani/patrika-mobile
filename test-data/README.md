# Mobile test-data

`MobileTests.csv` is the scenario source for the mobile (Appium) suite — the same
idea as the web layer's `patrika-web/test-data/`. Fill in rows; I turn each
automatable row into a test.

| Column | What to put |
| --- | --- |
| TC_ID | Unique id, e.g. `TC-MOB-07` |
| Module | Feature area: Home, Article, Search, Video, Epaper, Profile |
| Test Case Title | One line describing the check |
| Priority | High / Medium / Low |
| Automatable | Yes / No (only `Yes` rows become scripts) |
| Test Type | Positive / Negative |
| Platform | Android / iOS / Both |
| Screen | The screen it starts on (Home, Article, …) |
| Preconditions | State before the steps (e.g. "App on the home feed") |
| Test Steps | Numbered steps, `;`-separated |
| Test Data | Any input, e.g. `Card index: 0`, `Section: आपके लिए` |
| Expected Result | The observable pass condition |
| Actual Result / Status | Leave blank — filled on run |

Tips: keep Expected Result about what's *observable* (a headline shows, the feed
reloads), not implementation. New screens (Search, Profile…) are fine — I'll add
the screen object when I build those rows.
