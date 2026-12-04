# CLAUDE.md — Pathfinder (campus navigator template)

Hackathon prototype: reusable web campus navigator template (photo / text / voice localisation → destination in zh/en/ms → 3D route across outdoors, buildings and floors).
Priority: it runs end to end and the interfaces below stay stable. Every module follows this contract; change it only by agreement and update this file.

Stack (do not change): React + Vite (JS), Tailwind, Lucide React, Three.js + @react-three/fiber + @react-three/drei, zustand · Python 3.11, Flask + flask-cors, REST under /api · one campus pack per school under backend/campuses/<campus_id>/, all loaded into memory at startup; no database server · no DB, no Docker, no login, no TypeScript.

## Shared contract (copy verbatim into CLAUDE.md)

### Template: campus packs
- The product is a template: everything school-specific lives in a campus pack, and switching schools means switching packs, with no code changes.
- Pack layout: backend/campuses/<campus_id>/ containing campus.json, branding.json, landmark_refs/, test/, test_signs/, models/ (GLB), logo.png, ref_index.npz, campus_summary.md, plots/.
- branding.json: {"name": {"zh": "...", "en": "...", "ms": "..."}, "short_name": "...", "primary_color": "#1e6fd9", "logo": "logo.png", "languages": ["zh", "en", "ms"], "default_language": "en", "walking_speed_mps": 1.2}
- All packs load at startup, each with its own graph and CLIP index. The default pack comes from the CAMPUS_ID environment variable; every endpoint (including /api/refs and /api/dev/*) accepts an optional ?campus=<id>.
- GET /api/campuses → [{"id": "...", "name": {...}, "short_name": "...", "primary_color": "...", "logo_url": "...", "default": true|false}] (default is true only for the CAMPUS_ID pack); GET /api/campus?campus=<id> returns campus.json plus a "branding" field.
- The frontend picks the campus from ?campus=<id> (no ?campus= → the pack with "default": true) and takes the title, colours, logo and languages from branding. No component, prompt template or test hard-codes a school name.
- Paths: if a later prompt mentions backend/data/<file> for anything per-campus (campus.json, landmark_refs, test, test_signs, ref_index.npz, campus_summary.md, plots), use backend/campuses/<campus_id>/<file> instead.
- Any URL the backend returns for direct use in <img src> or similar (ref_image, logo_url, dev test image urls) always includes ?campus=<id>, e.g. /api/refs/L01/0.png?campus=demo-mini, because the browser fetches it without going through src/api.js.
- Tools take the campus id as an argument, e.g. python backend/tools/validate_campus.py xmum-demo.

### Coordinates and floors
- Units: metres. x points east, y points north, origin at the south-west corner of the campus.
- Floors are integers: -1 = basement (B), 0 = ground (G), 1, 2, 3… are upper floors. Display labels come from building.floor_labels, e.g. {"-1":"B","0":"G","1":"1"}.
- Outdoor nodes: building is null and floor is 0.
- Three.js mapping: world.x = x, world.z = -y, world.y = floor * FLOOR_HEIGHT (FLOOR_HEIGHT = 4). The exploded indoor view multiplies by EXPLODE_FACTOR, which the frontend controls.

### campus.json structure
{
  "meta": {"name": "XMUM (fictional demo campus)", "version": 1},
  "buildings": [
    {"id": "B1", "name": {"zh": "B1 栋", "en": "Block B1", "ms": "Blok B1"},
     "footprint": [[x, y], ...],          // polygon, counter-clockwise
     "floors": [-1, 0, 1, 2, 3],
     "floor_labels": {"-1": "B", "0": "G", "1": "1", "2": "2", "3": "3"},
     "entrances": ["B1_0_entrance_main"], // entrance node ids
     "has_indoor": true,
     "height_m": 18}
  ],
  "nodes": [
    {"id": "B1_1_109",
     "type": "room",          // room | entrance | junction | stairs | lift | toilet | facility | landmark | outdoor
     "name": {"zh": "包裹房", "en": "Parcel Room", "ms": "Bilik Bungkusan"},
     "aliases": ["拿包裹", "parcel", "109"],
     "building": "B1", "floor": 1, "x": 120.5, "y": 80.0,
     "room_number": "109",   // rooms only
     "category": "parcel",    // optional: toilet | parcel | clinic | atm | canteen | library | office | lecture_hall | prayer_room | gym | cafe | minimart
     "landmark_id": null}     // for landmark nodes, the landmarks[].id
  ],
  "edges": [
    {"from": "B1_1_c01", "to": "B1_1_109", "length_m": 6.0,
     "kind": "walk",          // walk | stairs | lift | door
     "accessible": true,      // false for stairs and steps
     "hint": {"zh": "经过布告栏", "en": "past the notice board", "ms": "melepasi papan kenyataan"}}  // optional
  ],
  "landmarks": [
    {"id": "L01", "node_id": "OUT_L01",
     "name": {"zh": "...", "en": "...", "ms": "..."}, "aliases": ["..."],
     "description": {"zh": "...", "en": "Red fountain outside the D6 dining hall", "ms": "..."},
     "model": null,           // e.g. "landmarks/L01.glb"; when null the frontend draws a placeholder shape
     "color": "#d94a3a", "shape": "fountain"}
  ],
  "areas": [                    // OPTIONAL, drawing only (never routed on): ground patches for plots / 3D
    {"id": "lake", "kind": "water",   // water | lawn | court | plaza
     "polygon": [[x, y], ...],        // counter-clockwise
     "name": {"zh": "...", "en": "...", "ms": "..."}}   // optional
  ]
}
Rules:
- All edges are undirected.
- Different floors of the same building connect only through edges of kind stairs or lift.
- Indoors and outdoors connect only through edges of kind door (entrance node ↔ outdoor node).
- Stairs edges have accessible=false; lift edges have accessible=true.

### API contract (JSON responses; on error return {"error": "message", "code": "error_code"} with a suitable HTTP status)
GET  /api/campus → the full campus.json
POST /api/locate
  - multipart/form-data: image=<file>          → photo localisation
  - JSON: {"text": "...", "lang": "zh|en|ms"}  → text description localisation
  → {"source": "image|text|sign", "low_confidence": false,
     "candidates": [{"node_id": "...", "name": {...}, "score": 0.0-1.0, "ref_image": "/api/refs/L01/0.png?campus=demo-mini" or null}]}
     // at most 3, sorted by score descending
POST /api/destination  {"text": "...", "lang": "zh|en|ms", "current_node": "..."(optional)}
  → {"type": "node", "node_id": "...", "accessible": true|false}
  | {"type": "category", "category": "toilet", "accessible": ...}
  | {"type": "clarify", "question": {"zh": "...", "en": "...", "ms": "..."}, "options": ["node_id", ...], "accessible": ...}
  // accessible is true when the user mentions they can't use stairs, a wheelchair, an injury, a trolley, etc.
POST /api/route  {"from": "node_id", "to": "node_id" or "to_category": "toilet", "accessible": false, "lang": "zh"}
  → {"to": "final destination node_id", "node_ids": [...], "length_m": 123.4,
     "segments": [{"kind": "walk|stairs|lift|enter|exit", "building": "B1"|null, "floor": 0, "to_floor": 1 (floor changes only), "node_ids": [...], "length_m": 30.2}],
     "steps": [{"index": 0, "text": "...", "text_all": {"zh": "...", "en": "...", "ms": "..."}, "node_id": "...", "building": null, "floor": 0}]}
POST /api/speech  multipart/form-data: audio=<webm/ogg/mp4/wav>
  → {"text": "...", "language": "zh|en|ms|mixed"}
GET  /api/refs/<landmark_id>/<filename>     → landmark reference screenshot
POST /api/dev/ref_upload (DEV_MODE only)  multipart: landmark_id, split=ref|test|sign, image → saves a screenshot
GET  /api/dev/test_images (DEV_MODE only) → [{"url": "...", "landmark_id": "..."}]

### Code conventions
- Backend: services are mostly pure functions so they are easy to unit test; data and models load once at startup, never per request.
- Frontend: every API call lives in src/api.js; global state (flow state, current location, destination, route, current step, language, accessible mode, focused building) lives in src/store.js.
- Multilingual fields are always {"zh", "en", "ms"} objects; the frontend picks the current language and falls back to en.
- Uploaded photos and audio are processed in memory only and never written to disk.
- Any place an AI returns must be an existing node_id in campus.json, checked in code.

## Project notes (not part of the contract)
- Layout: backend/api/* = one blueprint per endpoint (thin: parse + validate + call service); backend/services/* = logic. Mocks live in services so replacing a mock never touches api/.
- Mock status: locate_image, llm, speech and routing.find_route are mocks. routing.format_route (node path → segments/steps) is real and should be reused by the real pathfinder.
- Campus access: endpoints call `api.get_request_campus()` (reads ?campus=, falls back to config.CAMPUS_ID) and pass the Campus object to services; nothing uses a global campus.
- backend/data/ holds only shared, campus-independent files.
- demo-mini is a small test-fixture pack: tests target it explicitly via ?campus=demo-mini. Keep it small and valid; real schools get their own packs.
- Packs are generated, not hand-written: `python tools/generate_campus.py <campus_id>` builds campus.json, branding.json, logo.png and campus_summary.md from `tools/specs/<campus_id>.yaml` (deterministic; leaves landmark_refs/ test/ etc. alone). Edit the spec, never the generated JSON. `python tools/plot_campus.py <campus_id>` draws plots/. demo-mini is the only hand-written pack.
- A pack offering fewer languages (branding.languages, e.g. sample-uni = en + ms) still stores {zh, en, ms}; the generator fills missing languages with the English text.
- Validate a pack after editing it: `python tools/validate_campus.py <campus_id>` (no id = all packs); tests: `python -m unittest discover tests` (from backend/).
- 3D mapping helper: frontend/src/components/scene/constants.js (toWorld, FLOOR_HEIGHT).
