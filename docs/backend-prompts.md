# UniVector: Backend Prompts (v2)

Dec 5, 2026 · @gary · revised after the teammate's 3D map was merged into master (`bd9d455`)

## How to use

The whole frontend belongs to the teammate: `frontend/`, the pages, the 3D scene and the admin UI. These prompts cover only the backend, database, data and tools. Prompts 0, R and 1 have already run.

**What changed since v1**

- master already has a working 3D map page: the teammate's scene merged with our explore / navigate flow, plus the `xmum` pack with the campus-wide `models/map.glb`. The backend must not break what that page reads, so there is now a **compatibility rule** and a list of **frozen fields**, and Prompt D writes them into CLAUDE.md first.
- The campus roles are fixed (table below).
- Responses only grow: `route.to`, `campus.category_groups` and `campus.model` keep their current meaning; new data goes into new fields.
- Prompt D's contradictions are resolved (contact columns, rotation, cover image).
- The A* heuristic uses horizontal distance (provably admissible with our data).
- Prompt 3b exempts the campus-wide `map.glb`.
- New optional Prompt X: rebuild `xmum` with the generator so the real 3D campus also has full indoor data.
- Priorities and durations instead of clock times.

### Campus roles

| slug | What it is | Used for |
|---|---|---|
| `xmum` | Teammate's pack: real campus layout, `models/map.glb` (56 MB, committed on purpose, will not change), about 50 nodes, few indoor rooms | What the audience sees: the outdoor main flow on the real 3D campus. **The only published campus and the default** |
| `xmum-demo` | Generated from `specs/xmum-demo.yaml`: invented layout, 321 nodes, indoor floors, ramps, 50 facilities, extruded boxes (no model) | Tests, evaluation datasets, indoor / accessible / LLM acceptance. Imported as **draft** (not on the landing page); reach it with `?campus=xmum-demo` as a logged-in admin |
| `sample-uni` | Generated second school (en + ms) | The "any school works" moment: uploaded live through the admin console |
| `demo-mini` | Hand-written test data | Tests only; never change it |

Database state: `xmum` published + default; `xmum-demo` and `demo-mini` draft; `sample-uni` not imported (it is uploaded live in the demo). Keep it this way after every re-import: import xmum with `--publish --default`, xmum-demo without flags (a re-import keeps its draft status). Tests use their own SQLite database and import whatever they need. A draft campus answers `404 unknown_campus` to guests, so every curl check on xmum-demo below first logs in as admin and keeps the cookie (`curl -c cookies.txt` on `/api/auth/login`, then `-b cookies.txt`).

If Prompt X is done, `xmum` has the full data too and the demo uses only `xmum`.

### Order

| # | Prompt | Priority | Depends on | Time |
|---|---|---|---|---|
| 0 | Sync branches (git, no Claude Code) | Must | – | 5 min |
| 1 | D: database alignment and rules | Must | 0 | 1–1.5 h |
| 2 | A: API contract and read endpoints | Must | D | 1.5 h |
| 3 | 2: routing | Must | D (can run alongside A) | 2 h |
| 4 | 6: LLM understanding and rewriting | Should | 2 | 1.5 h |
| 5 | 9: admin API | Should (minimum: import, publish, set default, close edges) | A | 2 h |
| 6 | X: full xmum pack on map.glb | Optional | 2 | 1.5 h |
| 7 | 3b: Hi3D model import tools | Optional | D | when models exist |
| 8 | 7: speech to text | Optional | 6 | 1 h |
| 9 | 8: integration, evaluation and demo | Must | everything that was done | evening |

If time runs short, drop X, 7 and 3b first, then trim 9 to its minimum. The main flow only needs D, A, 2 and 8.

When the teammate can start: right away on master's map page. Once Prompt A is done, send `docs/api.md` and `docs/api-examples/`.

### Step 0: sync the branches (run yourself in PowerShell)

`backend` and `frontend` still point to `dd84ff5`; master has the merged 3D map, the xmum pack and a `campus_pack.py` change. Both are ancestors of master, so a fast-forward is enough:

```powershell
git checkout backend; git merge --ff-only master; git push origin backend
```

```powershell
git checkout frontend; git merge --ff-only master; git push origin frontend
```

Tell the teammate: continue from the `frontend` branch, not from the old zip, or photo localisation, landmarks and the hard-coded xmum offline pack come back.

## Rules

- Start a new Claude Code session for each prompt, run it from the repo root, and use plan mode first to check the approach before any code is written.
- Branches: run every backend prompt on `backend` and commit after each one once pytest passes. To run A and 2 at the same time, open two short branches from `backend` and merge A first.
- Merge rhythm: merge `backend` into master after Prompt A and after Prompt 6; the teammate then merges master into `frontend`. Before Prompt 8, merge both into master and run Prompt 8 on master.
- Folder ownership: the backend changes `backend/`, `docs/` and these root files: `CLAUDE.md`, `README.md`, `.env.example`, `pytest.ini`, `.gitignore`, `DEMO.md`, `ONBOARDING.md`, `start_demo.*`, `demo-assets/`. The teammate changes only `frontend/` and keeps frontend notes in `frontend/CLAUDE.md`. With neither side touching the other's files, merges do not conflict.
- `docs/api.md` is the contract. To change an endpoint, add a line to the change log at the end of api.md first, then tell the teammate.
- Compatibility rule: never rename or remove a response field the current frontend reads; add new fields next to it. Prompt D writes the frozen-field list into CLAUDE.md, and `backend/tests/test_frontend_compat.py` guards it.
- Claude Code must not commit; you commit yourself. API keys live only in `backend/.env`. Claude Code says what it wants to `pip install` / install before doing it.
- Re-importing a pack replaces that campus in the database, so admin edits (closed paths, edited details) are lost. Export first if they matter.
- Phase 1 protects only the main flow: pick a school → overview → 3D → search a place → pick the start by hand → outdoor route → arrive. The backend still supports indoor floors, cross-floor routes and accessible routes, but the demo does not depend on them.
- When something breaks, paste the full error back to Claude Code. If three attempts fail, go back to that prompt's acceptance criteria and drop that item.
- In the old prompt doc, Prompts 3 and 4 and the frontend part of Prompt 7 can go to the teammate as reference, but `docs/api.md` takes priority.

---

## Prompt D: Database alignment and shared rules

Makes our tables a superset of the teammate's 12-table design, writes the shared rules into CLAUDE.md, adds the new fields to the packs and re-imports them. Before running it, save the teammate's design as `docs/design/db-schema-campus3d.md`.

```text
Read CLAUDE.md and docs/design/db-schema-campus3d.md (the teammate's database design) first. Then read frontend/src/api.js, frontend/src/map-main.js, frontend/src/campus-main.js, frontend/src/landing-main.js, frontend/src/categories.js and frontend/src/scene/*.js READ-ONLY, to see which response fields the current pages use. This step changes only backend/, docs/ and root files; do not change any file in frontend/. All tests must pass.

## 0. Rules first (write into CLAUDE.md before anything else)
- frontend/ belongs to the teammate: backend sessions change no file in frontend/; the backend only serves frontend/dist (the output of npm run build) through Flask.
- docs/api.md is the contract between frontend and backend; to change an endpoint, first add a line to the change log at the end of api.md (date, what changed, whether it breaks compatibility) and update the contract tests.
- Compatibility rule: never rename or remove a response field the current frontend reads; add new fields next to it. Before changing any response, grep frontend/src for the field name.
- Frozen fields (what the current pages read; confirm against the frontend files above and correct this list if it is wrong):
  - GET /api/campuses: slug, name, short_name, logo_url, primary_color, languages, default, university, location, description, cover_url, building_count, facility_count
  - GET /api/campus/overview: slug, university, campus_name, location, country, description, cover_url, stats{buildings, facilities, indoor_buildings}, highlights[], start_points[] with place {node_id, name, type, category, group, building, building_name, floor, floor_label}
  - GET /api/campus: slug, model (campus-wide GLB file name or null), buildings / nodes / edges in pack format (buildings and nodes keyed by `id`, edges by `from` / `to`), category_groups as a {category: group} map, branding, logo_url
  - GET /api/campus/models/<file>?campus=
  - POST /api/understand: type, node_id, category, question, options, accessible
  - POST /api/route: request {from, to | to_category, accessible, lang}; response to (a node_key), node_ids, length_m, eta_s, segments, steps[{text, text_all, node_id, building, floor, kind}] with kind in walk | stairs | lift | door
  - auth endpoints; GET / PUT /api/me/settings: theme, language, accessible_default
  - Page URLs: map.html ?campus ?mode=explore|navigate ?from ?to ?q; campus.html ?campus
- Public ids are always the campus pack strings: slug for campuses, building_code for buildings (e.g. A3), node_key for places; never expose auto-increment database ids (except university_id in admin endpoints). Existing fields named node_id already hold node_keys; keep the field name.
- Names and descriptions are always multilingual objects {zh, en, ms}; the frontend picks the current language.
- Re-importing a pack replaces that campus in the database (admin edits are lost); export first if they matter.
- Add backend/tests/test_frontend_compat.py: for xmum-demo and xmum, call every endpoint above and assert every frozen field is present with the right type.

## 1. Schema principles
- Our schema is a superset of theirs: add the fields they have; keep the fields they lack but our features need.
- Do not follow their design on the points below, and explain why in docs/db-mapping.md:
  - Names and descriptions stay multilingual JSON (zh, en, ms), not single-language VARCHAR.
  - route_nodes keeps type (room, entrance, junction, stairs, lift, toilet, facility, outdoor) and floor: without floors and stairs / lift types there are no cross-floor or accessible routes.
  - route_edges keeps kind (walk, stairs, lift, door).
  - Keep slug, is_default, branding, footprint, floors, floor_labels, aliases, is_start_point, highlights: school switching, extruded 3D buildings, search and start-point picking depend on them.
  - The database name comes from DATABASE_URL in .env; univector or campus3d both work.
- Every new column is nullable or has a default; init_db.py upgrades an existing database in place and can be run repeatedly.
- Exactly three renames and one replaced column are allowed (listed below); no other existing column is dropped or renamed. Where an existing name differs slightly from their design, keep ours and note it in db-mapping.md.

## 2. Add
- universities: short_name, state, logo_path, website, updated_at
- campuses: address; latitude, longitude (nullable; we do no GPS, they only build an "Open in Google Maps" link); map_center_x/y/z, default_zoom, default_camera_x/y/z (default 3D view, nullable); updated_at.
  RENAME cover_image -> thumbnail_path (database column only: the pack key stays branding.cover_image, the API field stays cover_url, /api/dev/cover_upload now writes thumbnail_path).
- users: profile_image; account_status ENUM('active','inactive','suspended') default active; non-active users cannot log in (403, code=account_inactive); updated_at
- New table location_categories(category_id, code UNIQUE, name JSON, category_group, category_type ENUM('building','facility'), description, icon)
  - init_db fills it from backend/services/categories.py; category_type = 'building' when only buildings use the code, otherwise 'facility'
  - icon is a Font Awesome icon NAME without prefix, e.g. "book" (the frontend's icon() adds "fa-solid fa-")
  - buildings and facilities get a category_id foreign key (looked up by code on import; an unknown code gets a new row in group other)
  - GET /api/campus keeps category_groups as the {code: group} map (now built from this table) and ADDS categories: [{code, name, group, type, icon}]
- buildings: thumbnail_path; RENAME rotation_deg -> rotation_y and add rotation_x, rotation_z; scale_x/y/z (default 1); total_floors (from floors); latitude, longitude (nullable); is_accessible (true when it has an accessible entrance, computed on import); is_active (default true); updated_at.
  Pack format: `rotation_deg` stays the pack name for rotation_y; rotation_x, rotation_z, scale_x/y/z are new optional pack fields.
- facilities: position_x/y/z (from its node); floor_number (display label such as G or 1); opening_time, closing_time (TIME, nullable); open_days (nullable string such as "mon,tue,wed,thu,fri"); keep the operating_hours text; contact_number, contact_email, website; is_active; updated_at.
  REPLACE the contact JSON column: init_db copies existing contact {phone, email, url} into the three columns, then drops contact (the one allowed drop). The pack format keeps contact {phone, email, url}: split on import, merged back on export.
  Parse operating_hours on import: "HH:MM-HH:MM" with an optional day range in front ("Daily", "Mon-Fri", "Mon-Sat", "Sat-Sun") fills opening_time, closing_time and open_days; anything else leaves all three null.
- route_edges: is_bidirectional (default true; false = start -> end only); is_active (default true; routing skips false edges, used for closed paths); pathway_type ENUM('footpath','road','stairs','ramp','covered_walkway') nullable; keep points and note in db-mapping.md that it is their geometry_coordinates.
- recent_activity: activity_type ENUM('campus_view','building_view','facility_view','navigation'); RENAME created_at -> visited_at.
- recent_searches: RENAME created_at -> searched_at.
  (API output keys of /api/me/recent do not change in this prompt; Prompt A decides.)
- favourites: keep campus_id (theirs lacks it, but switching schools needs it); add a CHECK that exactly one of building_id and facility_id is set.
- user_settings: default_map_view ENUM('2d','3d'), show_building_labels, show_facilities, show_roads, default_campus_id; no show_trees (there are no trees in 3D); /api/me/settings reads and writes these fields (existing keys unchanged).
- Campus pack format: all new fields are optional in campus.json / branding.json and go through import and export; update the campus pack section of CLAUDE.md.

## 3. Generator, packs and re-import
- Generator and spec files:
  - Edge pathway_type: main roads road, small paths footpath, stair edges stairs, the B1 side-door ramp ramp; xmum-demo has at least one covered_walkway leading to A3 or B1.
  - University info: short_name, state; leave website and coordinates empty (fictional campus; admins can fill them later).
  - Give xmum-demo a name that differs from xmum on the landing page, e.g. en "XMUM Demo Data", zh "厦门大学马来西亚分校（演示数据）", ms "XMUM Data Demo", short_name "XMUM Demo". Change only the names, never ids.
  - Add pathway_type counts to campus_summary.md.
- Regenerate and validate xmum-demo and sample-uni. sample-uni: regenerate only, do not import.
- Re-import after init_db: xmum (published, default) and xmum-demo (draft, not default; it must stay off the landing page). xmum is hand-made (not generated): import it as it is; if new validation rules reject it, fix backend/campuses/xmum/campus.json by hand, list every change, and never touch models/map.glb.

## 4. Routing
- The current routing respects is_bidirectional and is_active; add tests.

## 5. Target schema (check db/models.py, db/schema.sql and CLAUDE.md against it)
universities(university_id PK, name, short_name, country, state, description, logo_path, website, updated_at)
campuses(campus_id PK, university_id FK, slug UNIQUE, campus_name, location, address, country, description JSON, thumbnail_path, model_path, latitude, longitude, map_center_x/y/z, default_zoom, default_camera_x/y/z, status ENUM('draft','published','archived'), is_default BOOL, branding JSON, created_at, updated_at)
location_categories(category_id PK, code UNIQUE, name JSON, category_group, category_type ENUM('building','facility'), description, icon)
buildings(building_id PK, campus_id FK, building_code (campus_id + building_code unique), name JSON, description JSON, appearance, category, category_id FK, position_x/y/z, rotation_x/y/z, scale_x/y/z, footprint JSON, floors JSON, floor_labels JSON, total_floors, height_m, has_indoor BOOL, is_accessible BOOL, is_active BOOL, model_path, thumbnail_path, latitude, longitude, updated_at)
route_nodes(node_id PK, campus_id FK, building_id FK NULL, node_key (campus_id + node_key unique), type ENUM('room','entrance','junction','stairs','lift','toilet','facility','outdoor'), floor INT, position_x/y/z, name JSON, aliases JSON, category, room_number, is_start_point BOOL)
route_edges(edge_id PK, campus_id FK, start_node_id FK, end_node_id FK, distance_m, kind ENUM('walk','stairs','lift','door'), accessible BOOL, hint JSON, points JSON, is_bidirectional BOOL, is_active BOOL, pathway_type ENUM('footpath','road','stairs','ramp','covered_walkway') NULL)
facilities(facility_id PK, campus_id FK, building_id FK NULL, node_id FK, facility_name JSON, description JSON, aliases JSON, category, category_id FK, room_number, floor INT, floor_number, position_x/y/z, operating_hours, opening_time TIME, closing_time TIME, open_days, contact_number, contact_email, website, is_active BOOL, updated_at)
users(user_id PK, username UNIQUE, email UNIQUE, password_hash, role ENUM('admin','user'), profile_image, account_status ENUM('active','inactive','suspended'), created_at, updated_at)
user_settings(setting_id PK, user_id FK UNIQUE, theme, language, accessible_default BOOL, default_map_view ENUM('2d','3d'), show_building_labels BOOL, show_facilities BOOL, show_roads BOOL, default_campus_id FK NULL)
recent_searches(search_id PK, user_id FK, campus_id FK, search_query, searched_at)
recent_activity(activity_id PK, user_id FK, campus_id FK, building_id FK NULL, facility_id FK NULL, activity_type ENUM('campus_view','building_view','facility_view','navigation'), visited_at)
favourites(favourite_id PK, user_id FK, campus_id FK, building_id FK NULL, facility_id FK NULL; CHECK: exactly one of building_id and facility_id)
- The landmarks table was dropped in Prompt R and must not come back.
- Re-export backend/db/schema.sql when done, for viewing in phpMyAdmin.

## 6. docs/db-mapping.md
- One table: every table and field in their design -> our table and field (same name, renamed, merged, or not adopted and why).
- Written for the teammate and for the System Design slide.

## Acceptance criteria
- init_db.py upgrades the existing local database (including the contact data migration) and can be run again
- demo-mini, xmum-demo and xmum import, export and re-import with identical data
- All tests pass, including test_frontend_compat.py; new tests for is_bidirectional, is_active, account_status, location_categories and operating_hours parsing
- CLAUDE.md has the rules from section 0 and the updated schema and pack sections
- git diff shows no change under frontend/

## Do not
- Change frontend/
- Turn multilingual fields into single-language ones
- Drop or rename columns other than the ones named above
- Implement any GPS positioning

When done: paste a summary of the init_db upgrade output, the xmum-demo and xmum stats after re-import (buildings, nodes, edges, facilities, start points), and every hand fix made to xmum/campus.json.
```

---

## Prompt A: API contract and read endpoints

Gives the teammate an API document they can build from, and adds the read endpoints the pages need. When it finishes, send `docs/api.md` and `docs/api-examples/` to the teammate.

```text
Read CLAUDE.md (including the compatibility rule and frozen fields), docs/db-mapping.md and the designs in docs/design/ (landing.html, navigation.html, user-side-blueprint.md) first. Also read frontend/src/*.js READ-ONLY to see which endpoints the current pages already call. This step adds the read endpoints the pages need, writes an API document the teammate can start from, and locks the formats with contract tests. Do not change frontend/.

## Place summary (one format used by search, details, highlights, start points and favourites)
{kind: building|place, building_code, node_key (the main entrance for buildings), name, category, group, icon, building_name, floor, floor_label, room_number, description, is_start_point, x, y}
(The overview's existing place objects keep their node_id field; add the new keys next to it.)

## Endpoints to add or extend (open to guests unless stated)
- GET /api/categories?campus= -> {groups: [{group, name, icon}], categories: [{code, name, group, type, icon, count}]}, only categories this campus actually uses
- GET /api/search?campus=&q=&group=&category=&limit=20 -> {results: [place summary + score]}
  - Search the zh/en/ms names, aliases, room numbers and building codes of buildings, rooms, facilities and start points; case-insensitive, ignoring spaces and punctuation
  - Scoring: exact > prefix > contains > similar (difflib, threshold 0.75); buildings first on ties
  - Empty q with group or category lists that whole category
  - Buildings and facilities with is_active=false do not appear
  - When logged in, write a recent_searches row (skip the same q from the same user within 30 seconds)
  - No LLM calls; full-sentence understanding stays in POST /api/understand
- GET /api/buildings/<building_code>?campus= -> place summary fields + total_floors, floor_labels, height_m, is_accessible, is_active, thumbnail_url, model_url, entrances: [{node_key, name, accessible}], floors: [{floor, label, places: [place summary]}]
- GET /api/places/<node_key>?campus= -> place summary fields + aliases, operating_hours, opening_time, closing_time, open_days, open_now, contact: {phone, email, website}
  - open_now uses CAMPUS_TZ from .env (default Asia/Kuala_Lumpur) and checks open_days; null when the times are missing
- GET /api/campus/overview: ADD google_maps_url (only with coordinates, otherwise null) and default_view: {center, zoom, camera} (computed from the campus bounds when the database has none)
- GET /api/campus: keep every frozen field (including the top-level `model` file name and the category_groups map) and ADD: model_url (campus-wide GLB URL or null); per building rotation_x/y/z, scale_x/y/z, model_url, thumbnail_url, is_active, is_accessible; per edge pathway_type, is_bidirectional, is_active; categories; default_view. Inactive buildings and edges are still returned (the frontend can grey them out)
- POST /api/me/activity {activity_type, building_code or node_key} -> writes recent_activity; guests get 204 and nothing happens; navigation is written by /api/route itself
- GET /api/me/recent -> {searches: [{q, searched_at}], activity: [{activity_type, place: place summary, visited_at}]}, up to 10 each, newest first
- /api/me/favourites: POST {building_code} or {node_key} (exactly one; a place must be a facility, otherwise 400, code=not_favouritable); GET -> [{place: place summary, created_at}]; DELETE ?building_code= or ?node_key=
- /api/me/settings: GET and PUT all user_settings fields: language, theme, accessible_default, default_map_view, show_building_labels, show_facilities, show_roads, default_campus (as slug)
- /api/me/recent and /api/me/favourites may change shape only if grep shows no current frontend use; otherwise keep the old keys next to the new ones. Either way, add a change-log line.

## Working with the teammate
- During development the teammate runs Vite (port 5173) and proxies /api to the backend, so no CORS is needed and cookies just work
- Add FLASK_HOST to .env (default 127.0.0.1); with 0.0.0.0 a teammate on the same Wi-Fi can reach your laptop. README explains how to find your IP and how to open port 5000 in Windows Firewall
- Optional CORS_ORIGINS (comma-separated, empty = off); when on, supports_credentials=True and never *

## docs/api.md
- Half a page up front:
  - How to connect to the backend
  - Coordinates: metres, x east, y north; in Three.js world.x = x, world.z = -y, world.y = floor × 4
  - Multilingual objects, and which ids are public
  - Image and model URLs already include ?campus=, use them as they are
  - Models: a campus may have one campus-wide GLB (`model` / `model_url`, e.g. xmum's map.glb, not meshopt-compressed) and per-building Hi3D GLBs (meshopt-compressed after Prompt 3b); always register MeshoptDecoder on GLTFLoader (harmless for uncompressed files); without any model, extrude the footprints
  - Error format {error: {code, message}} and every error code
  - Which endpoints need login and which are admin-only
  - The compatibility rule and the frozen fields
- One section per endpoint: method and path, parameters, request body, permission, a real response example (from an actual call on xmum-demo, long lists cut to 2-3 items), possible error codes
- A page-flow table following user-side-blueprint: landing (school search, featured campuses) -> overview -> 3D map explore, search, details, setup, navigating, arrived; for each step the endpoint it calls, and "already built" for what the current pages already do
- URL parameters: ?campus=<slug>; map.html ?mode=explore|navigate, ?from=<node_key>, ?to=<node_key>, ?q=<text>, ?place=<node_key> (open a details panel), ?demo=1, ?capture=cover
- A change log at the end
- docs/api-examples/: one JSON file with a real response for every GET endpoint plus route and understand, from xmum-demo, plus campus and overview for xmum; regenerated by backend/tools/dump_api_examples.py; usable as fake data without the backend

## Contract tests
- backend/contract/ holds a JSON Schema for every endpoint response; backend/tests/test_contract.py calls each endpoint and validates the response with jsonschema (tell me before installing jsonschema)
- Cover the existing endpoints too (campuses, campus, overview, understand, route, speech, auth, me)

## Acceptance criteria
- All pytest tests pass, including contract and frontend-compat tests
- Every curl example in api.md runs
- From api.md and api-examples alone you can tell what each page calls at each step
- git diff shows no change under frontend/

## Do not
- Change frontend/
- Rename or remove a frozen field
- Call an LLM in /api/search
- Expose auto-increment database ids

When done: list every endpoint in one table with method, path and permission; I will forward it to the teammate.
```

---

## Prompt 2: Routing and step-by-step directions

The algorithmic core. If you want to use the hackathon as practice, let Claude Code write only the tests and segment logic, and write A* yourself.

```text
Read CLAUDE.md and docs/api.md first. Implement backend/services/routing.py and replace the POST /api/route mock with the real implementation. Backend only; do not change frontend/. Follow the compatibility rule: the current map page reads route.to (a node_key), node_ids, length_m, eta_s, segments and steps[{text, text_all, node_id, building, floor, kind}].

## 1. Graph
- One directed graph (adjacency list) per campus: is_bidirectional=true edges are added in both directions, false only start -> end; is_active=false edges are left out
- Built when campus_store loads a campus; reload_campus rebuilds that campus's graph (an admin closing a path takes effect at once)
- Edge cost = length_m; kind=stairs adds +5 (climbing), kind=lift adds +15 (waiting). Both constants at the top of the file
- Service functions take a Campus object; no global state

## 2. Request
POST /api/route {from | from_building, to | to_category | to_building, accessible, lang}
- from and to are node_keys; from_building and to_building are building_codes meaning "this building": all its active entrances are candidates and the cheapest one is chosen
- to_category: the nearest active facility of that category
- Open to guests; when logged in, a successful route writes recent_activity (activity_type=navigation)

## 3. Shortest path
- Implement A* yourself. Heuristic: HORIZONTAL straight-line distance (x, y only). Why: stairs and lift edges join nodes at the same x, y but generated lift edges are 10 m long even across several floors, so a heuristic that counts 4 m per floor could overestimate and break A*. Horizontal distance never overestimates as long as every edge's length_m >= the horizontal distance between its ends
- Add that as a validator rule in validate_campus.py: length_m >= 0.99 × horizontal distance (curved edges: their polyline length); fix any pack data that fails, listing the fixes
- Keep a dijkstra() for comparison; multi-source / multi-target cases (from_building, to_building, to_category) use multi-source Dijkstra
- accessible=true skips edges with accessible=false
- Error codes: unknown_node, unknown_building, same_node, no_path; no_accessible_path when accessible mode finds nothing; when only closures block the way, the message says "some paths are closed"

## 4. Response (additive; add a change-log line in api.md)
Keep every current field with its current meaning (to stays the destination node_key) and ADD:
{from_place: place summary, to_place: place summary, path, arrival_entrance}
- path: the whole route as a polyline [[x, y, floor], ...]; edges with points are expanded along them
- eta_s: from branding.walking_speed_mps, plus extra time for stairs and lifts
- arrival_entrance: when the destination is inside a building, the node_key and name of the last entrance passed ("enter by the B1 side ramp")
- segments: walk (continuous walking on one floor of one building, or outdoors), enter / exit (door edges), stairs / lift (consecutive floor changes merged, with floor and to_floor); each has kind, building, floor, to_floor, node_ids, length_m, pathway_type

## 5. Structured steps (templates first, no LLM)
- In walk segments, turn left / turn right / go straight from direction changes: a turn only when consecutive vectors differ by > 35°, left or right by cross product (x east, y north; cross > 0 is a left turn)
- Give each step a reference when possible: a building passed, a room name, or the edge hint
- Use pathway_type: "follow the covered walkway for about 60 m", "take the ramp into the building"
- Templates in three languages, e.g.:
  zh「在 {X} 右转，走约 40 米到 {Y}」
  en「Turn right at {X} and walk about 40 m to {Y}」
  ms「Belok ke kanan di {X} dan berjalan kira-kira 40 m ke {Y}」
- Only generate the languages in that campus's branding.languages
- Floor changes: "Take the lift to level 1", "Take the stairs to level 3", floor names from floor_labels
- Entering and leaving: "Enter B1 by the side-door ramp", "Leave A3 by the main entrance" (building names from data, never hard-coded)
- Last step: "Arrive at the Parcel Room (109), on your left" (left/right only when it can be determined)
- Round distances to 5 m; merge straight walks under 5 m into the next step
- Every step has text (requested lang), text_all (all languages), kind, node_id, building, floor, path_index (index in path where this step starts)
- step.kind stays one of walk | stairs | lift | door (entering / leaving = door; the current page picks icons from these); if you need more detail add a separate field (e.g. action: turn_left | enter | arrive), not a new kind
- Keep a hook rewrite_steps(campus, steps, lang) that returns the template text by default. Prompt 6 replaces it; any exception must fall back to the template text

## 6. Tests (backend/tests/test_routing.py)
- Hand-made small graphs: A* matches Dijkstra
- 200 random pairs on xmum-demo, 50 on sample-uni and 50 on xmum: A* and Dijkstra costs match (error < 1e-6)
- One-way edges can only be walked forwards; is_active=false edges are avoided, and closing the only path returns no_path
- Accessible mode never uses an accessible=false edge; B1 steps scenario on xmum-demo: normal mode uses the main entrance, accessible mode uses the side ramp
- to_category="toilet" returns the cheapest toilet; to_building="A3" picks the nearest door
- Cross-floor routes have a stairs or lift segment with the right to_floor
- Turns: a small graph going north then east must produce "turn right"
- Every step kind is in walk | stairs | lift | door; route.to is a node_key (frontend compatibility)
- Performance: one query on xmum-demo < 50 ms
- networkx only as an optional comparison in tests; tell me before installing it

## 7. Sample routes for manual checking
backend/eval/route_pairs.py <campus_id>: 20 random start/end pairs (outdoor -> indoor, cross-floor, same floor, accessible), written as a Markdown table (start, end, length, segment count, accessible reachable, step text) to backend/eval/results/<campus_id>/routes.md, with each route drawn on the plot_campus top view as a PNG

## Acceptance criteria
- All pytest tests pass, including contract and frontend-compat tests
- curl on xmum-demo: from OUT_gate to to_building=A3 gives a sensible route with readable steps
- curl on xmum-demo: from OUT_d6_canteen to the B1 parcel room with accessible=true passes the side ramp and the lift
- curl on xmum: from OUT_south_gate to to_building=A3 works (the on-stage route)

## Do not
- Use networkx for the main implementation
- Rebuild the graph on every request
- Call an LLM here
- Change frontend/
```

---

## Prompt 6: LLM understanding and rewriting

Understanding places users mention (destination and start) and rewriting directions share one LLM client. The core rule: AI may only pick places from a list, never invent them.

```text
Read CLAUDE.md and docs/api.md first. Implement everything that uses a large language model: backend/services/llm.py, plus
(a) POST /api/understand (replace the mock; role=destination and role=start)
(b) the rewrite_steps hook in services/routing.py
Every function takes a Campus object; candidate lists, categories and the school name come from this school's data. Backend only; do not change frontend/. Keep every frozen field of /api/understand.

## LLM client (llm.py)
- chat_json(system: str, user: str, schema: dict, temperature: float = 0) -> dict
- Provider from LLM_PROVIDER = anthropic | openai_compatible | mock (default mock, so tests and offline work need no key)
  - anthropic: ANTHROPIC_API_KEY, LLM_MODEL (.env.example suggests claude-haiku-5-5 for speed; switch to claude-sonnet-5-5 if accuracy is low)
  - openai_compatible: LLM_BASE_URL, LLM_API_KEY, LLM_MODEL
  - mock: the current string matcher (services/matching.py) plus fixed answers by keyword
- Tell me which packages you will pip install before installing them
- JSON output only, validated with jsonschema; on failure retry once with the error added to the prompt, then raise LLMError
- 15-second timeout; log every call (duration, input length, retried or not)

## Key rule: AI picks, never invents
- Every call includes the candidate list: node_key + names in each language + aliases + a one-line description + building and floor
- The node_key returned must be in the list, checked in code; anything else is discarded
- The school name in the system prompt comes from branding; prompt templates never name a specific school
- If the list is too long, pre-filter with the /api/search scoring function and send the top 60
- Inactive buildings and facilities are not candidates
- On any LLM failure, fall back to the string matcher; the endpoint never fails because of the LLM

## (a) understand(campus, text, lang, role, current_node)
- Candidates: buildings (represented by their main entrance), rooms, facilities, start points; plus the location_categories this campus uses
- role=destination returns one of three types (format as in docs/api.md):
  - a clear place -> type=node
  - only a category ("nearest toilet", "want a drink") -> type=category
  - ambiguous (two places with the same kind of name) -> type=clarify, question in each language, options are candidate node_keys
- role=start ("我在图书馆门口", "I'm at the bus stop", "saya di kantin"): only type=node or type=clarify; prefer start points and entrances
- Also decide accessible: wheelchair, crutches, injured foot, trolley, pram, lots of luggage, cannot climb stairs, etc. -> true
- ADD a place field (place summary) to the response, and for clarify an options_detail with a place summary per option; add a change-log line in api.md
- Must handle: mixed zh/en/ms, colloquial speech, typos, synonyms ("拿快递" = parcel room, "看医生" = clinic, "solat" = prayer room, "nak pergi tandas" = toilet)
- If the place does not exist on campus: return type=clarify saying so, with the 3 closest options
- Put 3 examples in the prompt: one each in zh, en and ms, at least one mixing zh and en (generic places, no specific school)

## (b) rewrite_steps(campus, steps, lang)
- Input: the structured steps from routing (template text, node names, floors, distances, hint, pathway_type)
- Output: one natural, short, spoken-style sentence per step (zh ≤ 30 characters, en and ms ≤ 20 words); same number and order of steps
- Rewrite the whole route in all languages in one request (filling text_all), never one call per step; cache per route in memory
- Checks in code: every number in the output must appear in the input; no place names that are not in the input
- On failure or a failed check -> fall back to the template text; navigation must never stop

## Test sets and evaluation
- backend/eval/datasets/<campus_id>/destination_cases.json: at least 30 for xmum-demo (10 each in zh, en, ms, at least 6 mixed), 10 for sample-uni, 10 for xmum (the on-stage campus); each with expected type, node_key or category, and accessible
- backend/eval/datasets/<campus_id>/start_cases.json: at least 20 for xmum-demo and 5 for xmum, with the expected node_key
- Write them from each pack's campus_summary.md (for xmum, from its campus.json), never invent ids; phrasings must differ from the aliases or they measure nothing
- backend/eval/eval_llm.py <campus_id>: runs both sets and writes accuracy, every wrong case and average time to backend/eval/results/<campus_id>/llm.md and .json
- pytest (mock mode): schema validation, invalid node_keys discarded, role=start never returns category, rewrite failures fall back to templates, contract and frontend-compat tests pass

## Acceptance criteria
- With a real API key, python backend/eval/eval_llm.py xmum-demo runs and prints both accuracies
- curl /api/understand?campus=xmum-demo {"text": "I want to 去拿 parcel，我脚受伤了", "lang": "zh", "role": "destination"} -> type=node (the B1 parcel room), accessible=true
- curl /api/understand?campus=xmum-demo with a name that really exists twice in xmum-demo's campus_summary.md (check first; e.g. an office or discussion room) -> type=clarify with both options
- curl /api/understand?campus=xmum-demo {"text": "我在 D6 食堂门口", "lang": "zh", "role": "start"} -> type=node
- curl /api/understand?campus=xmum {"text": "我在南门", "lang": "zh", "role": "start"} -> type=node, OUT_south_gate
- /api/route steps are natural language; offline or with LLM_PROVIDER=mock they are still the template text

## Do not
- Let the LLM compute routes or distances
- Put API keys in code or commit them
- Change frontend/
```

---

## Prompt 9: Admin API

The template depends on this step: only admins can upload packs, publish schools and set the default, and they can also edit details and close paths. This step builds only the endpoints; the teammate builds admin.html from api.md. **Minimum if short on time:** import, publish / unpublish, set-default, close / reopen edges, users.

```text
Read CLAUDE.md and docs/api.md first. Implement all backend endpoints for the admin console (under /api/admin, all @admin_required). The teammate builds the UI; you write only endpoints, tests, and the Admin section of docs/api.md. Do not change frontend/.

## General
- After every successful change, call campus_store.reload_campus(slug); no restart
- Changes are written only to the database; GET .../export writes a campus pack back. Re-importing a pack replaces the campus and loses admin edits: say so in the import response and in api.md
- Update updated_at on change; after changing accessible on an entrance or edge, recompute the building's is_accessible
- Uploaded images: png, jpg, webp only, up to 5 MB, stored as webp (tell me before installing anything for image conversion; Pillow is already a dependency)

## Universities
- GET /api/admin/universities; POST {name, short_name, country, state, description, website}; PUT /api/admin/universities/<university_id>; POST /api/admin/universities/<university_id>/logo

## Campuses
- GET /api/admin/campuses -> all campuses (including draft and archived), each with building, node and facility counts, model count (campus-wide + per building), whether it has a cover, latest validation result, updated_at
- POST /api/admin/campuses/import: upload a pack zip (campus.json, branding.json, optional models/, thumbnails/, logo.png, cover.*) or a school spec YAML (the server generates the pack with generate_campus.py), with a university_id
  Flow: unzip to a temp folder -> safety checks (reject path traversal like ../ and absolute paths; only json, yaml, png, jpg, webp, glb; unzipped total < 200 MB) -> validate_campus -> copy to backend/campuses/<slug>/ -> import_campus -> status=draft -> return the validation report (errors, warnings, stats) and import_seconds
  An existing slug is refused unless overwrite=1 is passed (then the old campus and its admin edits are replaced)
- POST /api/admin/campuses/<slug>/publish and /unpublish (becomes archived)
- POST /api/admin/campuses/<slug>/set-default: only one default campus (clear the others in the same transaction); only published campuses can be default
- PUT /api/admin/campuses/<slug>/overview: campus_name, description, location, address, latitude, longitude, highlights (node_key list), start_points (node_key list; rewrites is_start_point; outdoor nodes only), default view (map_center, default_zoom, default_camera)
- POST /api/admin/campuses/<slug>/cover (stored in thumbnail_path)
- PUT /api/admin/campuses/<slug>/branding: multilingual name, short_name, primary_color, accent_color, languages, default_language, walking_speed_mps
- GET /api/admin/campuses/<slug>/export -> the campus pack zip (exported from MySQL, models and images included)
- DELETE /api/admin/campuses/<slug>: only draft or archived; never the default campus

## Buildings, places and paths
- PATCH /api/admin/campuses/<slug>/buildings/<building_code>: name, description, category, is_active
- POST /api/admin/campuses/<slug>/buildings/<building_code>/thumbnail
- PATCH /api/admin/campuses/<slug>/places/<node_key>: name, aliases, description, category, operating_hours, opening_time, closing_time, open_days, contact_number, contact_email, website, is_active
- GET /api/admin/campuses/<slug>/edges?closed=1 -> closed edges (with names of both ends)
- PATCH /api/admin/campuses/<slug>/edges {from, to, is_active, pathway_type, hint}: find the edge by its two node_keys; routing avoids it immediately

## Categories
- GET /api/admin/categories; POST {code, name, group, type, icon}; PUT /api/admin/categories/<code> (code cannot change); categories in use cannot be deleted

## Users
- GET /api/admin/users?q= -> username, email, role, account_status, created_at (never the password hash)
- PATCH /api/admin/users/<username> {account_status, role}: not on yourself; at least one active admin must always remain

## Tests
- Guests and normal users calling any /api/admin/* get 401 and 403
- A zip with ../ paths, absolute paths or disallowed extensions is rejected, leaving nothing on disk or in the database
- Import sample-uni -> draft -> invisible to normal users -> published, appears in /api/campuses -> after set-default it is the only default
- A failed import leaves nothing in the database (transaction rollback) and nothing under backend/campuses/
- Closing an edge makes /api/route take another way; reopening restores it
- A facility set to is_active=false no longer appears in /api/search or to_category
- Suspended users cannot log in; the last admin cannot be deactivated
- Contract tests cover every admin endpoint

## Acceptance criteria
- With curl: log in as admin -> upload the sample-uni pack -> publish -> set as default -> it appears in /api/campuses and /api/route works, with no restart and no code change; then set xmum back as default
- The Admin section of docs/api.md is complete with a real example per endpoint

## Do not
- Build the admin UI
- Let uploaded files land anywhere outside backend/campuses/ and the temp folder
- Return password hashes
- Change frontend/
```

---

## Prompt X (optional): full xmum pack on the real map.glb

Gives the on-stage campus the same depth as xmum-demo (indoor floors, ramps, many rooms) without moving anything the 3D model is aligned to. Run after Prompt 2.

```text
Read CLAUDE.md, backend/campuses/xmum/ (campus.json, branding.json; do not open models/map.glb), backend/tools/specs/xmum-demo.yaml, xmum-demo's campus_summary.md and backend/tools/generate_campus.py first. Goal: generate xmum from a spec, so the campus that has the real 3D model (models/map.glb) also has full indoor data. Backend and data only; do not change frontend/.

## Spec backend/tools/specs/xmum.yaml
- Building ids, names, categories, heights and footprints come from the current xmum campus.json. The footprints are calibrated to map.glb: copy them exactly, never move or resize them
- Outdoor paths follow the current xmum outdoor nodes and edges (as roads / curves); keep the current named outdoor places, aliases and start points with the same node ids where possible (OUT_south_gate, OUT_D6_front, OUT_RES_front, ...)
- Keep existing entrance positions; keep the accessible / steps distinction of the current pack (e.g. the A3 north accessible entrance)
- Indoor floors and rooms for the buildings with has_indoor, modelled on xmum-demo (library, parcel room, offices, labs, discussion rooms, toilets, lifts, stairs), with descriptions, opening hours and pathway_type
- Branding stays as it is (name, colours, languages); highlights from the new rooms

## Generator
- Support a top-level `model` in specs (campus-wide GLB file name, written to campus.json) and polygon footprints if not yet supported
- Every other spec must produce byte-identical output (add a determinism test for xmum-demo and sample-uni)

## Replacing the pack
- Generate into a temp folder first, validate, then compare with the current xmum pack: every building, start point and named outdoor place must still exist (same id, or list the mapping)
- Only then replace backend/campuses/xmum/campus.json, branding.json and campus_summary.md; never touch models/map.glb
- Re-import xmum (published, default)

## Acceptance criteria
- validate_campus.py xmum passes; at least 250 nodes; at least 5 start points
- On xmum: OUT_south_gate -> the library goes indoors to the right floor; an accessible route to the parcel room exists
- All tests pass (frontend-compat included)
- The teammate checks in the page that labels and routes still sit on the model

## Do not
- Move or resize xmum footprints
- Modify, re-compress or re-export map.glb
- Change frontend/
```

---

## Prompt 3b (optional): Hi3D model import tools

Hi3D is used by hand on its website; this step writes the input-image prompts, then aligns, compresses and imports the exported models. Mainly for xmum-demo and sample-uni (xmum already has its campus-wide model). `hi3d_prompts.py` can run early so the teammate can start making images.

**Manual part**

1. Run `python backend/tools/hi3d_prompts.py xmum-demo` to get an input-image prompt per building (in the pack's `hi3d_prompts.md`).
2. Make one image per building with an AI image tool: the whole building, plain white background, 3/4 top-down view. Name images by building code (`A1.png` …) and keep them; import turns them into thumbnails.
3. Generate models in Hi3D, export `.glb`, name them by building code (`A1.glb` …) and put them in the same folder as the images.
4. Import everything with batch mode; have the teammate check orientation and size in the page, and re-import any wrong one with `--rotate`.

```text
Read CLAUDE.md and docs/api.md first. Every building's 3D look can come from Hi3D (an AI platform that turns images into 3D models). People generate and export the models on the Hi3D website; you handle prompts, alignment, compression and import. Do not call any Hi3D API, and do not change frontend/.

## 0. The campus-wide model exception
- backend/campuses/xmum/models/map.glb (56 MB) is a campus-wide model committed on purpose and will not change. Do not modify, re-compress, re-import or move it, and do not apply the per-building rules below to it
- A campus may have a campus-wide model (campuses.model_path), per-building models (buildings.model_path), both, or neither

## 1. Conventions (update CLAUDE.md and docs/api.md)
- buildings.model_path is a file name in the pack's models/ folder (e.g. B1.glb); when empty the frontend falls back to the extruded footprint (or the campus-wide model)
- Models are aligned on import: origin at the footprint centre, lowest point at y = 0, units in metres. The frontend places them at the footprint centre and applies rotation_y; scale is normally 1
- Navigation always follows footprints and nodes; models are only for looks
- GET /api/campus/models/<filename>?campus=<slug> returns model/gltf-binary with cache headers
- Add a "Loading models" section to api.md: GLTFLoader + MeshoptDecoder; show the extruded building first and swap in the model when loaded; keep the extrusion if loading fails; store building_code in userData on every mesh of a building

## 2. Import tool backend/tools/import_model.py
Usage: import_model.py <slug> <building_code> <file> [--rotate degrees] [--image input image]
- Prefer .glb; convert .obj with trimesh; stop on other formats and list the supported ones (tell me before installing trimesh)
- Check it opens; print triangle count, texture sizes, file size, bounding box
- Normalise: Y up; centred on x/z, lowest point y = 0
- Fit the footprint's bounding rectangle and height_m: apply --rotate first; without it, align the model's long side with the footprint's long side. Then scale each axis to fill; if the three scale factors differ by more than 1.5×, use uniform scaling instead and warn that a closer input image would help
- Compress: npx @gltf-transform/cli optimize (merge meshes, textures down to 1024 px as webp, meshopt); fall back to trimesh simplification if it cannot install. Targets: ≤ 3 MB and ≤ 50k triangles per building; warn if a campus's per-building models exceed 40 MB in total
- Write: copy to backend/campuses/<slug>/models/<building_code>.glb; update the model field in the spec file and campus.json; update buildings.model_path, rotation_y, scale_x/y/z in the database; run validate_campus.py; reload if the server is running
- --image: trim the white border, resize to 800×600, save as thumbnails/<building_code>.webp and set buildings.thumbnail_path
- Batch mode: import_model.py <slug> --dir <folder>; file names are building codes; a png / jpg with the same name is used as the input image; finish with a table (code, triangles, size, scale factors, warnings)
- import_campus_model.py <slug> <file>: registers a campus-wide GLB (campuses.model_path). If meshes carry building codes (mesh name or userData.building_id), print any that do not match; if none do (photogrammetry, like xmum's map.glb), say so and skip that check
- Admin upload: POST /api/admin/campuses/<slug>/buildings/<building_code>/model (multipart: model, optional image, rotate) runs the same pipeline; skip if Prompt 9 has not run yet

## 3. Input-image prompts backend/tools/hi3d_prompts.py <slug>
- One English prompt per building for an AI image tool, saved to the pack's hi3d_prompts.md
- One shared style prefix for the whole campus, e.g. isometric 3/4 view, single building isolated on plain white background, clean modern Malaysian university architecture, soft daylight, no people, no trees, no text
- Per building: floor count, length/width/height ratio (from footprint and height_m), appearance, which side the main entrance faces; write the target size after each code

## 4. Validation and tests
- validate_campus.py: when model is set (campus or building) the file must exist; print total model size
- Test: generate a small box GLB and a white-background image with trimesh, import as a demo-mini building, check the scaled bounding box matches footprint and height_m (5% tolerance), the thumbnail exists, /api/campus has model_url and thumbnail_url, validation passes; restore demo-mini afterwards

## Acceptance criteria
- After batch-importing xmum-demo's models, every building in /api/campus has model_url and thumbnail_url
- A missing or broken model makes the import tool fail cleanly and leave everything as it was
- xmum's map.glb is unchanged (same file hash before and after)
- All tests pass

## Do not
- Call Hi3D or any other external 3D API
- Put models in frontend/public (they belong to the campus pack)
- Commit a new per-building model over 10 MB
- Use Hi3D for interiors
- Change frontend/
```

---

## Prompt 7 (optional): Speech to text

The backend only listens: Whisper turns a recording into text and recognises navigation commands such as "next" and "repeat". Recording and read-aloud (speechSynthesis) run in the browser and are the teammate's.

```text
Read CLAUDE.md and docs/api.md first. Implement the real POST /api/speech (backend/services/speech.py), replacing the current 501 mock. The teammate does recording and read-aloud in the frontend; you do only the backend, the evaluation script, and docs/api.md updates. Do not change frontend/. Tell me what you will install (faster-whisper, ffmpeg or PyAV) before installing it.

## POST /api/speech?campus=<slug>
- faster-whisper, model size from WHISPER_MODEL (default small), device=cpu, compute_type=int8; load on the first request and reuse it (startup must not block)
- Accept multipart audio in webm, ogg, mp4 and wav (decode with ffmpeg or PyAV; README explains installing ffmpeg on Windows and macOS)
- No fixed language; let the model detect it
- Build initial_prompt from this school's data: building names, the most common room names and aliases, start point names (about 200 characters total); never hard-code any school's words
- Return {text, language: zh|en|ms|mixed, command: next|previous|repeat|stop|null, duration_s}
  - Languages outside these three become mixed; text with Chinese plus a fair amount of Latin letters is also mixed
  - command is set only when the whole utterance is a navigation command: "下一步 / next / seterusnya" -> next, "上一步 / back / sebelum" -> previous, "重复 / repeat / ulang" -> repeat, "停 / stop / berhenti" -> stop; otherwise null
- Limits 15 seconds and 2 MB; beyond them 400 (code=audio_too_long or audio_too_large); no recognisable speech gives code=no_speech; missing ffmpeg or model gives code=speech_not_ready with a hint to type instead
- Audio is processed in memory or a temp file and deleted right after; never stored
- Optional: SPEECH_PROVIDER=api uses an OpenAI-compatible transcription API (LLM_BASE_URL, LLM_API_KEY) with the same response format

## docs/api.md
- Update the /api/speech section and add "Recording tips for the frontend": MediaRecorder with audio/webm;codecs=opus first, audio/mp4 on Safari; do not upload recordings under 0.5 seconds; phone browsers need HTTPS for the microphone (for the demo, Vite's @vitejs/plugin-basic-ssl works)
- Spell out the flow: send the text to POST /api/understand (role=start when picking the start, role=destination when searching a destination); on the landing page put the text into the school search box; when command is not null, switch steps directly without calling understand
- Add a change-log line

## Evaluation backend/eval/eval_speech.py <campus_id>
- Read recordings from backend/eval/datasets/<campus_id>/speech/ (the team records 20 on a phone: zh, en, ms and mixed, wav or m4a) and speech_cases.json (file name, what was said, expected node_key or category)
- For each: transcribe -> /api/understand (role=destination) -> check; record transcript and time
- Write end-to-end accuracy and a transcript table to backend/eval/results/<campus_id>/speech.md; with no recordings, print a note and exit normally

## Tests
- A generated silent wav returns no_speech
- Too long, too large and unsupported formats return the right error codes
- Unit tests for command parsing in all three languages
- Other endpoints keep working when the Whisper model or ffmpeg is missing
- Contract tests updated

## Acceptance criteria
- curl uploading a wav to /api/speech returns text
- The small model transcribes 5 seconds of speech in under 3 seconds on a laptop CPU; if slower, README says to use base
- All pytest tests pass

## Do not
- Store user recordings
- Add paid third-party speech SDKs
- Change frontend/
```

---

## Prompt 8: Integration, evaluation and demo

Run in the evening, once the teammate's frontend can `npm run build`. No new features: connect, fix edges, produce numbers, prepare the demo.

```text
Read CLAUDE.md and docs/api.md first. The backend modules are done and the teammate builds the frontend in frontend/. This step connects the backend, fills edge cases, produces the evaluation report and prepares the demo. Add no new features; if something is missing, list it and ask me. Do not change frontend/; list any wrong frontend calls or frontend problems you find in docs/frontend-issues.md for the teammate (also check frontend/src/scene/campus-layer.js: its campus-model scale heuristic, 1 unit -> 1000 m, only fits xmum's map.glb).

Campus roles: xmum is on stage (real 3D, outdoor main flow); xmum-demo has the full data (indoor, accessible, evaluation); sample-uni is the template moment. If Prompt X was done, xmum also covers the indoor and accessible steps.

## 1. End-to-end tests backend/tests/test_e2e.py
Run the full chain with the Flask test client (LLM_PROVIDER=mock, offline) on xmum-demo, xmum and sample-uni (import and publish sample-uni through the admin endpoints first), checking permissions as guest, normal user and admin:
  a. GET /api/campuses?q= finds the school; GET /api/campus/overview has stats, highlights and start_points
  b. GET /api/search?q=library (and "图书馆") returns the library first; GET /api/buildings/A3 has places grouped by floor
  c. POST /api/route: on xmum, from=OUT_south_gate, to_building=A3 -> the last step reaches an A3 entrance; the same on xmum-demo from OUT_gate
  d. POST /api/understand: role=start "我在 D6 食堂门口" -> type=node; role=destination "我要去拿包裹，我脚受伤了" -> type=node, accessible=true (xmum-demo); one English sentence on sample-uni
  e. /api/route (accessible=true) -> no accessible=false edge; steps non-empty, each with text, text_all, node_id, path_index
  f. Admin closes one edge on the south gate -> A3 route on xmum -> the same request returns a different route -> reopen it
  g. Normal user: favourites, recent searches, recent activity and settings all read and write
- Search the backend code for hard-coded school names (XMUM, B1, A3, etc.) and leftovers of landmark, locate, clip; none may appear outside campus packs, specs and test data
- Confirm no mocks are left (except LLM_PROVIDER=mock)

## 2. One evaluation report
- backend/eval/run_all.py <campus_id>: runs eval_llm, eval_speech (skipped with a note when there are no recordings) and route_pairs, measures average response time per endpoint, and writes backend/eval/results/<campus_id>/SUMMARY.md:
  | Metric | Result | Samples | Notes |
  Covering: destination understanding accuracy, start understanding accuracy, end-to-end voice accuracy, number and correctness of manually checked routes, average response time per endpoint, time to onboard a new school, model count and total size
- SUMMARY.md opens with: "xmum uses a 3D model of the campus with a hand-made route network; xmum-demo is invented data using XMUM building names; the start point is always chosen by the user, with no live positioning" (adjust if Prompt X was done)
- List the 2 most typical errors per metric for the Limitations and Improvements slide

## 3. Demo support
- backend/tools/create_demo_users.py: one demo admin and one normal user, passwords from DEMO_ADMIN_PASSWORD and DEMO_USER_PASSWORD, none in code
- POST /api/dev/demo_reset (DEV_MODE or admin) and a matching CLI tool: reopen all closed edges, clear the demo user's recent records and favourites, set the default campus to DEMO_DEFAULT_CAMPUS (.env, default xmum), delete sample-uni (so the template moment can be shown again); the teammate's ?demo=1 reset button calls it
- Pack sample-uni as demo-assets/sample-uni.zip for uploading in the admin console
- DEMO.md: live demo steps and what to say at each:
  1. Search "Xiamen" on the landing page and pick xmum -> overview -> Explore 3D Campus (real model)
  2. Search "library" -> A3 details -> Directions here -> start: the "South Gate" chip (say: the start is chosen by you, no GPS) -> route -> step through -> arrive
  3. Admin closes one edge on the way, route again, it detours
  4. (phase 2) On xmum if Prompt X was done, otherwise switch to "XMUM Demo Data": say "我要去拿包裹，我脚受伤了", start "我在 D6 食堂门口" -> accessible route via the B1 side ramp and lift to the parcel room
  5. Switch to English and read directions aloud; ask once more by voice in mixed language "I want to 去拿 parcel"
  6. Template moment: admin uploads sample-uni.zip -> validation passes -> publish (import time shown) -> back on the landing page it is searchable and navigable right away
  Also: fallback plan if something breaks (where the recorded video is), and a pre-demo checklist (projector resolution, microphone permission, zh and ms voices on this machine, backend status table all green, map.glb loads in under N seconds on this laptop, run demo_reset once)

## 4. Stability and deployment
- On startup the backend self-checks and prints a status table: MySQL connection, at least one active admin, every campus pack validates, each school has a cover and models (campus-wide or per building), ffmpeg and Whisper available, LLM configured (otherwise a note that it runs in mock mode), whether frontend/dist exists; GET /api/health returns the same information while keeping its current status and campuses fields
- Every endpoint has timeouts and friendly errors; LLM or Whisper failures return clear error codes so the frontend can fall back to typing or template directions
- Flask serves the pages in frontend/dist (index.html, campus.html, map.html, admin.html, whichever exist); without dist, the landing route shows one line: "The frontend is not built yet; run npm run build in frontend first"
- The demo runs as one process at http://localhost:5000
- start_demo scripts (.bat for Windows, .sh for macOS/Linux): check the environment -> run npm run build if frontend/package.json exists -> start the backend -> open the browser at the landing page

## 5. ONBOARDING.md: the template's product manual
- Step by step, how to onboard a new school: write the school spec -> generate and validate the pack -> hi3d_prompts.py for input-image prompts -> generate models in Hi3D and batch-import (or one campus-wide model) -> upload a cover -> set branding, description, highlights and start points -> upload and publish in the admin console -> run the evaluation
- What a school must provide: building and room lists, floor plans or evacuation maps, building photos, logo and colours
- Build sample-uni from an empty spec to its first route, timing each step; put the total in SUMMARY.md

## 6. README wrap-up
- One page: project summary, text architecture diagram (browser -> Flask API -> MySQL / campus packs / LLM / Whisper), how to start, how to regenerate packs, how to run the evaluation, environment variable table, known limitations

## Acceptance criteria
- All pytest tests pass
- python backend/eval/run_all.py xmum-demo produces SUMMARY.md
- After one-click start_demo, the teammate's pages open at http://localhost:5000; after demo_reset, the backend steps of DEMO.md run 3 times in a row without errors

## Do not
- Add new features
- Change frontend/
- Put any password in code or commit it
```

---

## Handoff checklist for the frontend teammate

Send these once Prompt A is done; after each later prompt, forward the new lines in the api.md change log.

**Files to send**

- `docs/api.md`: every endpoint, the page-flow table, URL parameters, how to load models
- `docs/api-examples/`: real response JSON, usable as fake data without the backend
- `docs/db-mapping.md`: how their database design maps to ours
- `docs/design/`: the two Gemcoder designs and the UX blueprint
- The "start the backend" part of README, or your IP if you run with `FLASK_HOST=0.0.0.0`

**Already on master (from the merge)**

The 3D map page: campus-wide GLB or extruded footprints, building labels and markers, popups, indoor exploded floors, route tube with arrows, standard / accessible route cards, step list, minimap, day / night, camera presets, quality, explore mode with category groups, common-start chips, typed start / destination through `/api/understand`. Removed on purpose: photo localisation, landmarks, the offline xmum pack, the "scenic route".

**Still to build, and which endpoints it uses**

| Frontend work | Endpoints |
|---|---|
| Landing and overview polish (search, featured campuses, Google Maps link) | `/api/campuses`, `/api/campus/overview` |
| Map left panel: search results, building details, place details (hours, open now, contact) | `/api/search`, `/api/categories`, `/api/buildings/<code>`, `/api/places/<node_key>` |
| Record a view when details or an overview open | `POST /api/me/activity` (guests too; returns 204) |
| Login, favourites, recent records, settings (remember right-panel toggles) | `/api/auth/*`, `/api/me/*` |
| Closed edges drawn grey; per-building Hi3D models via GLTFLoader + MeshoptDecoder | `/api/campus`, `/api/campus/models/*` |
| Draw the route from `path` and highlight the current step with `steps[].path_index` | `/api/route` |
| Clarify options with details, no second call | `/api/understand` (`place`, `options_detail`) |
| Cover capture: `map.html?capture=cover` takes one campus shot and uploads it | `/api/dev/cover_upload` or `/api/admin/campuses/<slug>/cover` |
| Voice: MediaRecorder upload; read-aloud with speechSynthesis; switch steps when `command` is set | `/api/speech` → `/api/understand` |
| Admin console `admin.html` | `/api/admin/*` (after Prompt 9) |
| Reset button for `?demo=1`, and the D key that auto-runs demo step 2 | `/api/dev/demo_reset` (after Prompt 8) |
| Build: `npm run build` outputs to `frontend/dist`, which Flask serves | none |

**Four agreements to make clear to the teammate**

- Public ids are only slug, building_code and node_key; every name is {zh, en, ms} and the frontend picks the language.
- The start point is picked by the user; the UI labels it "start chosen by you" and never shows a fake GPS.
- If an endpoint they need is not in api.md, they tell you first rather than faking data in the frontend.
- The backend only adds fields; anything they already use keeps working. If something disappears, it is a bug: report it.
