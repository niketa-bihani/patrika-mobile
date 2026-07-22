# Patrika Web Layer (Playwright)

The web automation layer of the [unified Patrika framework](../README.md). Async
Playwright driving www.patrika.com. It is **not** a standalone project: settings,
dependencies, and ignore rules all live at the repo root, and this layer reads
the shared root `.env` through `config.settings.WebSettings`.

## Layout

```
patrika-web/
├── pages/            # Page Object Model
│   ├── base_page.py  # BasePage — shared click/fill/get_text/wait/screenshot...
│   ├── home_page.py  # homepage object
│   └── login_page.py # login/OTP flow object
├── tests/
│   ├── test_home_page.py       # homepage content blocks (TC-HP-*)
│   └── test_login_from_csv.py  # data-driven login tests from LoginTest.csv
├── utils/
│   ├── csv_loader.py # CSVDataLoader — loads/filters test-data CSVs
│   └── test_helpers.py
├── test-data/        # CSV test cases
├── conftest.py       # Playwright fixtures (browser/context/page) from WebSettings
└── pytest.ini        # async config + markers
```

The page objects deliberately mirror the method names of the mobile layer's
`screens/` objects, so a test reads the same whether it drives the site or the app.

## Running

Configuration comes from the **root** `.env` (`BASE_URL`, `HEADED`, `SLOW_MO`,
`TIMEOUT`) — see the root [README](../README.md) for one-time setup.

```powershell
cd patrika-web
..\.venv\Scripts\python.exe -m pytest                       # whole web suite
..\.venv\Scripts\python.exe -m pytest -m smoke              # smoke only
..\.venv\Scripts\python.exe -m pytest tests\test_login_from_csv.py -v
```

Set `HEADED=true` in the root `.env` to watch the browser. A self-contained HTML
report lands in `reports/pytest-report.html`.

## More

- **[LOGIN_AUTOMATION_GUIDE.md](docs/LOGIN_AUTOMATION_GUIDE.md)** — the CSV-driven
  login tests: LoginPage methods, CSV schema, test flows, and how to extend them.
- **[docs/automation-handover.html](docs/automation-handover.html)** — the web
  layer's engineering handover (debugging notes, coverage, roadmap).
