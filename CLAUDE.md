# CLAUDE.md — UniVector

UniVector is an AI campus navigation web app (Malaysia AI Hackathon 2026): outdoor + multi-floor indoor routes in 3D; the user picks the school, explores the campus and chooses a starting point (search, a building, a common starting point, or text / voice such as "I'm at the library entrance"), in Chinese, English and Malay — built as a **template** where any school works by swapping in a campus pack.

User flow: landing page (pick a school) → campus overview → 3D map (explore mode / navigation mode).

**Never `git commit` or `git push` automatically. The user commits and pushes themselves.**

## Tech stack (do not change without agreement)
- Frontend: plain JavaScript (no React/Vue/any framework), Vite multi-page (`index.html` landing / school picker, `campus.html` campus overview, `map.html` 3D map, `admin.html` admin), `three` (npm), Tailwind CSS 3 (npm + PostCSS), `@fortawesome/fontawesome-free` (npm). **No CDNs.**
- Backend: Python 3.11+, Flask 3, SQLAlchemy 2.x + PyMySQL, python-dotenv, pytest.
- Database: MySQL / MariaDB (XAMPP), utf8mb4 tables and connections. Tests fall back to in-memory SQLite.
- Dev: Vite (5173) proxies `/api` to Flask (127.0.0.1:5000).
- Browser only: no PWA, service worker, Capacitor, Electron or app packaging. A phone browser is enough.

## Layout
```
CLAUDE.md README.md .env.example .gitignore .gitattributes pytest.ini
docs/design/            landing.html, navigation.html — the look both pages follow; user-side-blueprint.md — UX plan
backend/
  app.py                create_app() factory; `python backend/app.py` runs the dev server; serves frontend/dist when built
  config.py             settings from env / .env
  db/models.py          SQLAlchemy models (11 tables)    db/session.py  engine + sessions
  db/schema.sql         generated CREATE statements (phpMyAdmin); regenerate: init_db.py --schema
  api/                  blueprints: campus, understand, route, speech, auth, me, dev, admin
                        api/__init__.py: ApiError, get_request_campus(), campus_file_url()
  services/             campus_store.py (in-memory Campus objects), campus_pack.py (validate/import/export),
                        categories.py (category -> group), auth.py (users, lockout, decorators),
                        understand.py / routing.py (MOCKS), matching.py (string matching = non-AI fallback),
                        history.py, text.py
  tools/                init_db.py (create + upgrade tables), import_campus.py, export_campus.py, create_admin.py,
                        generate_campus.py (pack from specs/<id>.yaml; school-agnostic, deterministic),
                        validate_campus.py (routing checks + stats), plot_campus.py (plots/*.png), geometry.py
  tools/specs/          school descriptions: xmum-demo.yaml, sample-uni.yaml (a new school = a new spec)
  campuses/demo-mini/   tiny hand-written test campus — test data, do not change
  campuses/xmum-demo/, sample-uni/   GENERATED packs — edit the spec and re-run generate_campus.py, never the JSON
  tests/                pytest
frontend/
  index.html campus.html map.html admin.html vite.config.js tailwind.config.js postcss.config.js
  src/landing-main.js campus-main.js map-main.js admin-main.js   one entry per page
  src/api.js            the ONLY place that calls the backend
  src/store.js          global state: getState / setState / subscribe (campus, lang, user, mode, start, ...)
  src/i18n.js           t(key), pickText(multilingual), applyI18n()
  src/categories.js     the 8 category groups (order, icons, labels) for the category buttons
  src/ui/               dom helpers, branding, header (lang switcher, login modal)
  src/scene/ src/admin/ src/voice/   filled by later modules (see their README.md)
```
Mocks live in `services/`; `api/` only parses and validates. Later modules replace service internals, never the endpoint format.

## Coordinates and data rules
- Metres. **x points east, y points north.** Floor is an integer: -1 = B, 0 = G, 1 = level 1, … Display names come from `building.floor_labels`.
- Three.js mapping: `world.x = x`, `world.z = -y`, `world.y = floor × 4` (× `EXPLODE_FACTOR` in the exploded indoor view).
- Node types: `room, entrance, junction, stairs, lift, toilet, facility, outdoor`.
- Edge kinds: `walk, stairs, lift, door`. Every edge has `length_m` and `accessible`. Edges are undirected.
  Different floors connect **only** through `stairs` or `lift`; inside (node.building set) and outside (building null) connect **only** through `door`.
- Every user-facing name / description / hint is a multilingual object `{zh, en, ms}`; only the languages in that school's `branding.languages` are required.
- **AI may only pick places from a candidate list, never invent them** (every node_id an AI returns must exist in the campus). **Every AI feature has a non-AI fallback** when it fails (string matching, pick-from-list, type instead of speak).
- **The starting point is picked by the user; never pretend there is GPS.** The user searches, clicks a building in 3D, picks a "common starting point" or says / types where they are (`/api/understand` role=start). The UI says clearly that the start was chosen by hand.
- **The 3D scene contains only buildings** (plus the route and markers). Step texts refer to building names, room names and edge hints.
- Looks: each building's 3D appearance is a GLB made with Hi3D (`model`). Navigation uses only footprints and nodes; models are only for looks. When `model` is null or fails to load, the frontend extrudes the footprint instead. Hi3D models have no interiors: indoor floors are always generated by code.
- Optional data (descriptions, opening hours, contact, cover image, edge points, …) is hidden in the UI when missing.

## Campus pack format (import / export)
```
backend/campuses/<slug>/
  campus.json                         buildings, nodes, edges (required)
  branding.json                       (required)
  logo.png                            optional
  cover.png                           optional campus cover image (branding.cover_image; cover.jpg / cover.webp also fine)
  models/*.glb                        Hi3D models of buildings
  campus_summary.md, plots/           produced by later modules
```
Runtime data lives in MySQL; packs are only for import/export. Images and models stay on disk; the DB stores only their paths (relative to the pack, e.g. `models/A1.glb`).

### campus.json
Top level: `{ "model"?: string|null, "buildings": [], "nodes": [], "edges": [] }` (`model` = optional campus-wide GLB, file name in models/). Any other top-level key is rejected.

**buildings[]**
| field | type | req | notes |
|---|---|---|---|
| id | string | yes | unique, e.g. `"A1"` |
| name | multilingual | yes | |
| category | string | yes* | e.g. academic, dining, residence (*may be null) |
| footprint | `[[x, y], ...]` | yes | ≥ 3 points, counter-clockwise |
| floors | int[] | yes | e.g. `[-1, 0, 1, 2]` |
| floor_labels | `{ "<floor>": string }` | yes | a label for every floor, e.g. `{"-1":"B","0":"G","1":"1"}` |
| height_m | number > 0 | yes | |
| has_indoor | bool | yes | false = no indoor nodes / no indoor view |
| model | string \| null | no | file name in `models/` (Hi3D GLB) |
| rotation_deg | number | no | model rotation about the vertical axis |
| appearance | string | no | one English sentence describing the look (Hi3D input images) |
| description | multilingual | no | one sentence about the building (info panel) |

**nodes[]**
| field | type | req | notes |
|---|---|---|---|
| id | string | yes | unique, e.g. `"A1_1_101"`, `"OUT_gate"` |
| type | enum | yes | one of the 8 node types |
| building | string \| null | yes | building id; null outdoors |
| floor | int | yes | 0 outdoors; must be in the building's floors |
| x, y | number | yes | metres |
| name | multilingual | no | junctions usually have none |
| aliases | string[] | no | any language; used for matching |
| category | string | no | toilet, canteen, atm, office, lecture_hall, lab, library, clinic, parcel, prayer_room, … |
| room_number | string | no | |
| is_start_point | bool | no | a "common starting point" (main gate, bus stop, car park, hostel area, …); needs a `name`; written only when true |
| description | multilingual | no | only room / facility nodes with a category; stored on the facilities row |
| operating_hours | string | no | free text, e.g. `"Mon-Fri 08:00-22:00"`; only room / facility nodes with a category (facilities row) |
| contact | `{phone?, email?, url?}` | no | strings; only room / facility nodes with a category (facilities row) |

**edges[]**: `from` (node id, req), `to` (node id, req), `kind` (enum, req), `length_m` (number ≥ 0, req), `accessible` (bool, req; false for stairs and steps), `hint` (multilingual, optional, e.g. "up the ramp"), `points` (`[[x, y], ...]`, optional: intermediate points of a curved path, drawing only — routing uses `length_m`).

### Category groups
Every building / node `category` belongs to one of 8 groups; the frontend shows one category button per group.
The mapping lives in `backend/services/categories.py` and reaches the frontend as `category_groups` in `GET /api/campus`; a category not listed below falls into `other`.

| group | categories |
|---|---|
| academic | academic, lecture_hall, classroom, tutorial_room, lab, studio, faculty, department |
| administration | administration, office, registrar, finance, admissions, student_service |
| library | library, study_room, reading_room |
| accommodation | accommodation, residence, hostel, dormitory |
| food_beverage | food_beverage, dining, canteen, cafe, restaurant, food_court, convenience_store, minimart |
| facilities | facilities, sports, gym, auditorium, hall, clinic, atm, bank, parcel, printing, shop, laundry, swimming_pool |
| transport | transport, parking, car_park, bus_stop, drop_off, gate |
| other | other, toilet, prayer_room, lounge (and anything unknown) |

### branding.json
`name` (multilingual, req), `short_name` (req), `logo` (file name or null), `primary_color` (`#rrggbb`, req), `accent_color` (`#rrggbb`), `languages` (subset of `["zh","en","ms"]`, req), `default_language` (one of languages, req), `walking_speed_mps` (number > 0, req), `location` (string, optional), `country` (string, optional), `description` (multilingual, optional; short campus description), `cover_image` (image file name in the pack, e.g. `cover.png`, optional), `highlights` (node id list, optional: the "popular destinations" on the campus overview; must be named nodes), `university` (`{name, country, description}`, optional; defaults to the English name).
`location`, `country`, `description` and `cover_image` are stored in their own `campuses` columns (not inside `campuses.branding`) and merged back on export.

### Import / export rules
- `import_campus.py <slug> [--publish] [--default]`: validates (unique ids, edge endpoints exist, highlights exist, enums, floor/door rules, languages, optional fields), then imports in **one transaction**; on failure everything is rolled back. An existing slug is deleted first (in the same transaction) — this also deletes that campus's favourites and recent rows. Without flags a re-import keeps the previous status/default.
- Every `room` or `facility` node with a `category` also gets a `facilities` row (with its description, opening hours and contact).
- `export_campus.py <slug> [--out DIR]` writes campus.json + branding.json back from the DB. Import → export → import is lossless (tested).
- Restart Flask after importing (or call `campus_store.reload_campus(slug)`).

## MySQL tables (backend/db/models.py; utf8mb4, InnoDB)
- `universities(university_id PK, name, country, description)`
- `campuses(campus_id PK, university_id FK, slug UNIQUE (= pack folder), campus_name, location, country, description JSON, cover_image, model_path, status ENUM('draft','published','archived'), is_default BOOL, branding JSON, created_at)`
- `buildings(building_id PK, campus_id FK, building_code, name JSON, category, position_x/y/z (footprint centroid), footprint JSON, floors JSON, floor_labels JSON, height_m, has_indoor BOOL, model_path, rotation_deg, appearance, description JSON)` — `rotation_deg`/`appearance` added for lossless export
- `route_nodes(node_id PK, campus_id FK, building_id FK NULL, node_key (pack id; UNIQUE with campus_id), type ENUM(8 types), floor INT, position_x, position_y, position_z (= floor × 4), name JSON, aliases JSON, category, room_number, is_start_point BOOL)`
- `route_edges(edge_id PK, campus_id FK, start_node_id FK, end_node_id FK, distance_m, kind ENUM('walk','stairs','lift','door'), accessible BOOL, hint JSON, points JSON)`
- `facilities(facility_id PK, campus_id FK, building_id FK NULL, node_id FK, facility_name JSON, category, room_number, floor INT, description JSON, aliases JSON, operating_hours, contact JSON)`
- `users(user_id PK, username UNIQUE, email UNIQUE, password_hash, role ENUM('admin','user'), created_at)`
- `user_settings(setting_id PK, user_id FK UNIQUE, theme, language, accessible_default BOOL)`
- `recent_searches(search_id PK, user_id FK, campus_id FK, search_query, created_at)`
- `recent_activity(activity_id PK, user_id FK, campus_id FK, building_id FK NULL, facility_id FK NULL, created_at)`
- `favourites(favourite_id PK, user_id FK, campus_id FK, building_id FK NULL, facility_id FK NULL)`

Existing databases: `python backend/tools/init_db.py` also upgrades tables in place (adds new columns, drops removed tables / columns); re-import the packs afterwards.

Services never query the DB for campus data: `services/campus_store.py` loads every **published** campus at startup into a `Campus` object (`buildings`, `nodes` dict, `edges`, `adj` adjacency list, `branding` incl. campus info, `university`, `campus_name`, `pack_dir`, `start_point_ids`, `highlight_ids`, `facility_count`) with `get_campus(slug)`, `list_campuses()`, `default_slug()`, `reload_campus(slug)`. All later service functions take a `Campus`.

## API contract
Everything is under `/api`, JSON in and out (UTF-8, Chinese not escaped).
- **Campus selection:** every campus-related endpoint accepts `?campus=<slug>`; without it the default campus is used; an unknown campus → `404 unknown_campus`. Admins may also address draft/archived campuses.
- **Errors** always look like `{"error": {"code": "...", "message": "..."}}` with a suitable HTTP status. Common codes: `bad_request` 400, `login_required` 401, `forbidden` 403, `not_found` 404, `method_not_allowed` 405, `payload_too_large` 413 (uploads > 10 MB), `internal_error` 500.
- **File URLs** returned to the frontend always carry `?campus=<slug>` (because `<img src>` bypasses api.js).
- `lang` is `zh|en|ms`; anything else falls back to the campus `default_language`.

### Campus (real)
- `GET /api/health` → `{status: "ok", campuses: int}`
- `GET /api/campuses[?q=]` → `[{slug, name (multilingual), short_name, logo_url (string|null), primary_color, languages, default (bool), university, location, description (multilingual|null), cover_url (string|null), building_count, facility_count}]` — published only. `?q=` searches university, campus name (any language), short name, location and country (case-insensitive substring). Admin with `?all=1`: all campuses, each with an extra `status`.
- `GET /api/campus?campus=` → `{slug, model, buildings[], nodes[], edges[], category_groups: {category: group}, branding, logo_url}` (pack format, for the 3D scene; `branding` includes location / country / description / cover_image / highlights).
- `GET /api/campus/overview?campus=` → `{slug, university, campus_name, location, country, description, cover_url, stats: {buildings, facilities, indoor_buildings}, highlights: [place], start_points: [place]}`
  where a place summary is `{node_id, name (multilingual), type, category, group, building, building_name (multilingual|null), floor, floor_label (string|null)}`.
- `GET /api/campus/logo?campus=` → the logo file. `GET /api/campus/cover?campus=` → the cover image (`404 not_found` without one).
- `GET /api/campus/images/<path>?campus=` → a file under `plots/` (png/jpg/jpeg/webp). `..`, absolute paths, backslashes → `400 bad_path`; missing → `404 not_found`.
- `GET /api/campus/models/<filename>?campus=` → `models/<filename>` (.glb/.gltf only, no sub-folders).

### Navigation (mocks today; the format is final)
- `POST /api/understand` `{text, lang, role: "destination"|"start" (default destination), current_node?}`
  - `role=destination` (where to go) → one of `{type: "node", node_id, accessible}` · `{type: "category", category, accessible}` · `{type: "clarify", question (multilingual), options: [node_id], accessible}`. Nothing matched → clarify with the campus `highlights`.
  - `role=start` (where the user is, e.g. "I'm at the library entrance") → only `{type: "node", ...}` or `{type: "clarify", ...}` (same shapes). A building name matches that building's named entrances; common starting points rank slightly higher; nothing matched → clarify with the common starting points.
  `accessible` is true when the text says the user needs a step-free route (wheelchair, injury, trolley…). Errors: `bad_request` 400 (text / role), `unknown_node` 404 (bad current_node). Mock: string match on names, aliases, building names and categories; Prompt 6 swaps in the LLM (the matcher stays as its fallback).
- `POST /api/destination` `{text, lang, current_node?}` — old path, an alias of `/api/understand` with `role=destination`.
- `POST /api/route` `{from, to | to_category, accessible (default false), lang}`
  → `{to, node_ids, length_m, eta_s, accessible, segments: [{kind, building, floor, to_floor, node_ids, length_m}], steps: [{text, text_all (multilingual), node_id, building, floor, kind}]}`
  `to` = the final node (useful with `to_category`); `to_floor` is set for stairs/lift segments, otherwise null; `eta_s = length_m / walking_speed_mps`.
  Errors: `unknown_node` 404, `same_node` 400, `no_path` 404, `no_accessible_path` 404 (reachable only via steps/stairs), `unknown_category` 404, `bad_request` 400.
  Mock: BFS (fewest edges); with `accessible=true` edges with `accessible=false` are skipped; one step per segment.
- `POST /api/speech` (multipart `audio`) → `{text, language: "zh"|"en"|"ms"|"mixed"}`. Mock: `501 speech_not_ready`.
- Logged in: a successful destination call (role=destination) is written to `recent_searches`, a successful route to `recent_activity` (best effort; never fails the request).

### Auth and personal data
- `POST /api/auth/register {username, email, password}` → `201 {user_id, username, role: "user"}` and logs in. Always a normal user (any `role` in the body is ignored). Errors: `invalid_username` (3–32 of `A-Z a-z 0-9 _ . -`), `invalid_email`, `weak_password` (< 8 chars) 400; `username_taken`, `email_taken` 409.
- `POST /api/auth/login {username, password}` → `{user_id, username, role}`. Errors: `invalid_credentials` 401; `too_many_attempts` 429 (5 failures per username + IP lock it for 5 minutes).
- `POST /api/auth/logout` → `{ok: true}` · `GET /api/auth/me` → `{user_id, username, role}` or `401 login_required`.
- `GET /api/me/settings` → `{theme: "dark"|"light", language: "zh"|"en"|"ms"|null, accessible_default: bool}`; `PUT /api/me/settings` with any of those keys → same shape.
- `GET /api/me/favourites?campus=` → `[{favourite_id, campus, type: "building"|"facility", building, node_id, name}]`; `POST /api/me/favourites?campus= {building}` or `{node_id}` (room/facility with a facilities row) → `201` (200 if it already existed); `DELETE /api/me/favourites/<id>` → `{deleted: id}`. Errors: `unknown_building`, `unknown_node` 404.
- `GET /api/me/recent?campus=` → `{searches: [{query, created_at}], activity: [{building, node_id, name, created_at}]}` (latest 20 each, newest first).
- All `/api/me/*` → `401 login_required` for guests.

### Development (DEV_MODE=1, or a logged-in admin)
- `POST /api/dev/cover_upload?campus=` multipart `image` (PNG/JPEG/WebP) → `201 {saved: "cover.png", url}`. Saves the pack's `cover.<png|jpg|webp>` (replacing an older cover), sets `campuses.cover_image`, updates the pack's `branding.json` and reloads the campus. Errors: `missing_file`, `bad_image` 400.
- Without DEV_MODE: guests 401, normal users 403.

### Admin (`/api/admin/*`, every route `@admin_required`: guest 401, user 403)
- `GET /api/admin/campuses` → `[{slug, campus_name, university, name, status, default, created_at, counts: {buildings, nodes, facilities}}]`
- Prompt 9 adds: create universities/campuses, import packs, publish/unpublish, set default.

## Users and roles
- Roles: `admin`, `user`. **Guests can use the whole navigation flow** (the demo must never get stuck on a login page).
- Logged-in users also get favourites, recent searches, recently visited, personal settings.
- Only admins: create universities/campuses, import packs, publish/unpublish, set default campus.
- Flask session cookie: HttpOnly, SameSite=Lax, Secure when `PRODUCTION=1`. Passwords: werkzeug `generate_password_hash` / `check_password_hash`. Login rotates the session.
- Decorators `@login_required`, `@admin_required`, `@dev_or_admin_required` (services/auth.py). **Permissions are always checked on the backend**; hiding buttons on the frontend is only convenience.
- First admin: `python backend/tools/create_admin.py` (prompts, or reads `ADMIN_USERNAME` / `ADMIN_EMAIL` / `ADMIN_PASSWORD`). There is no default password anywhere.
- CSRF: SameSite=Lax cookies + JSON/multipart-only endpoints; enough for the hackathon.

## Code rules
- **No hard-coded school content** anywhere in code (names, colours, logos, buildings): everything comes from the campus pack / branding. demo-mini is test data only.
- Insert user or server text with `textContent` / `el()`; **never build HTML strings with `innerHTML`**.
- All backend calls go through `frontend/src/api.js`; global state lives in `frontend/src/store.js`.
- AI picks only from candidate lists and its output is checked in code; every AI feature has a non-AI fallback.
- Secrets (DB password, SECRET_KEY, API keys) only in `.env` — never in code or Git.
- Uploaded audio is processed in memory; only `/api/dev/cover_upload` writes files (the pack's cover image).
- The starting point is picked by the user; never pretend there is GPS. The 3D scene contains only buildings.
- Code, identifiers, comments, commit messages in English. Talk to the user in Chinese.

## Common commands (repo root)
```powershell
python backend/tools/init_db.py                               # create DB + tables, upgrade old tables (add --schema to rewrite schema.sql)
python backend/tools/import_campus.py demo-mini --publish --default
python backend/tools/export_campus.py demo-mini --out C:/tmp/demo-mini
python backend/tools/create_admin.py
python backend/app.py                                         # Flask on http://127.0.0.1:5000
cd frontend; npm run dev                                      # Vite on http://localhost:5173
cd frontend; npm run build                                    # then Flask also serves the pages from frontend/dist
python -m pytest                                              # SQLite unless TEST_DATABASE_URL is set
python backend/tools/generate_campus.py xmum-demo             # spec -> campus.json, branding.json, logo, campus_summary.md
python backend/tools/validate_campus.py xmum-demo             # exit 1 on any error; no id = every pack
python backend/tools/plot_campus.py xmum-demo                 # plots/overview.png + one PNG per indoor floor
```
