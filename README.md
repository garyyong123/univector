# UniVector

AI campus navigation for the browser: pick a school, look around its 3D campus and get outdoor and
multi-floor indoor routes, in Chinese, English and Malay, with an accessible (lifts and ramps only) mode.
You choose your own starting point (search, click a building, a common starting point, or say / type
"I'm at the library entrance") — UniVector never pretends to have GPS.
UniVector is a **template**: a school is a *campus pack* (`backend/campuses/<slug>/`), so any campus works
without code changes. The bundled `demo-mini` pack is a tiny fictional campus used by the tests.

> Status: project skeleton. Database, users, campus pack import/export and every endpoint exist;
> the AI endpoints (`/api/understand`, `/api/route`, `/api/speech`) are mocks with the final
> response format. Routing, 3D, the full UI, LLM, voice and the admin console come next.
> Developer guide and the full API contract: [CLAUDE.md](CLAUDE.md).

## Requirements
- Python 3.11+ and Node.js 20.19+ or 22.12+ (required by Vite 8)
- MySQL or MariaDB — the easiest is **XAMPP** (bundles MariaDB + phpMyAdmin)

## Setup from zero

### 1. Start MySQL
Install [XAMPP](https://www.apachefriends.org/), open the **XAMPP Control Panel** and click **Start** next to **MySQL**
(or run `C:\xampp\mysql_start.bat`). On macOS: XAMPP → *Manage Servers* → *MySQL Database* → *Start*.
The XAMPP default account is `root` with an empty password.

### 2. Configure `.env`
Windows (PowerShell):
```powershell
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"
```
macOS:
```bash
cp .env.example .env
python3 -c "import secrets; print(secrets.token_hex(32))"
```
Paste the printed value into `SECRET_KEY=` in `.env`. Change `DATABASE_URL` if your MySQL user has a password:
`mysql+pymysql://USER:PASSWORD@localhost:3306/univector?charset=utf8mb4`.

### 3. Backend
Windows (PowerShell):
```powershell
pip install -r backend/requirements.txt
python backend/tools/init_db.py
python backend/tools/import_campus.py demo-mini --publish --default
python backend/tools/create_admin.py
```
(`init_db.py` also upgrades tables of an older database in place; re-import your packs afterwards.)
macOS:
```bash
pip3 install -r backend/requirements.txt
python3 backend/tools/init_db.py
python3 backend/tools/import_campus.py demo-mini --publish --default
python3 backend/tools/create_admin.py
```
`create_admin.py` asks for a username, email and password (there is no default password).

### 4. Frontend
```powershell
cd frontend
npm install
cd ..
```

### 5. Run (two terminals)
Terminal 1 — Flask API on http://127.0.0.1:5000:
```powershell
python backend/app.py
```
Terminal 2 — Vite dev server on http://localhost:5173 (proxies `/api` to Flask):
```powershell
cd frontend
npm run dev
```
(On macOS use `python3 backend/app.py`.) Then open:
- http://localhost:5173/ — landing page: search and pick a school
- http://localhost:5173/campus.html?campus=demo-mini — campus overview
- http://localhost:5173/map.html?campus=demo-mini — 3D map (explore mode / navigation mode)
- http://localhost:5173/admin.html — admin console

Guests can use all navigation features; logging in adds favourites, recent places and saved settings.

### 6. Tests
```powershell
python -m pytest
```
Without extra setup the tests run on in-memory SQLite. To run them against MySQL, create a **separate** database
(its tables are dropped on every run!) and set `TEST_DATABASE_URL`:
```powershell
$env:TEST_DATABASE_URL = "mysql+pymysql://root:@localhost:3306/univector_test?charset=utf8mb4"
python -m pytest
```
```bash
TEST_DATABASE_URL="mysql+pymysql://root:@localhost:3306/univector_test?charset=utf8mb4" python3 -m pytest
```
(Create it once in phpMyAdmin or with `CREATE DATABASE univector_test CHARACTER SET utf8mb4;`.)

Production build of the frontend: `cd frontend; npm run build` (output in `frontend/dist/`). Flask then serves
the pages too (http://127.0.0.1:5000/, `/campus.html`, `/map.html`, `/admin.html`), no Vite needed.

## Adding a school
Easiest: write `backend/tools/specs/<slug>.yaml` (copy `sample-uni.yaml`), then run
`python backend/tools/generate_campus.py <slug>`, `python backend/tools/validate_campus.py <slug>` and
`python backend/tools/plot_campus.py <slug>`. Or by hand:
1. Create `backend/campuses/<slug>/` with `campus.json` and `branding.json` (format in [CLAUDE.md](CLAUDE.md#campus-pack-format-import--export)), plus optional `logo.png`, `cover.png` and `models/*.glb`.
2. `python backend/tools/import_campus.py <slug> --publish` (add `--default` to make it the default campus).
3. Restart `python backend/app.py`. Export back to a pack any time with `python backend/tools/export_campus.py <slug>`.

## Troubleshooting
- `Can't connect to MySQL server` — MySQL is not started in XAMPP, or `DATABASE_URL` has the wrong port/user.
- `'cryptography' package is required` — you are using a standalone MySQL 8 server: `pip install cryptography`.
- Chinese shows as `???` — the database was created without utf8mb4; drop it and run `init_db.py` again.
- The page says "No published campus yet" — run the `import_campus.py ... --publish` step, then restart Flask.
- Login says "Too many failed logins" — wait 5 minutes (or restart Flask, the counter is in memory).

## License & Copyright

Copyright © 2026 Team ECT. All rights reserved.

UniVector was developed by Team ECT for the ATOX × Watcha × TAMAPUSC AI Hackathon.

The source code, designs, and original project materials may not be copied, modified, redistributed, or commercially used without prior permission from Team ECT.

