# Pathfinder: campus navigator template

Reusable web campus navigator. The user tells the app where they are (photo, text or voice) and where they want to go (Chinese, English or Malay). The app then shows the route in 3D, from outdoors into buildings and across floors, with step-by-step directions.

Everything school-specific lives in a **campus pack** under `backend/campuses/<campus_id>/`; switching schools means switching packs, with no code changes. The bundled `demo-mini` pack is a small test fixture (the tests use it); each real school gets its own pack.

**Current stage: skeleton.** Every endpoint returns mock data that follows the contract in [CLAUDE.md](CLAUDE.md).

## Requirements
- Python 3.11+ (3.12 also works)
- Node.js 20+

## Run

Backend (http://localhost:5000):
```bash
cd backend && pip install -r requirements.txt && python app.py
```

Frontend (http://localhost:5173; `/api` is proxied to port 5000):
```bash
cd frontend && npm install && npm run dev
```

Open http://localhost:5173 (uses the default pack, CAMPUS_ID) or pick one with http://localhost:5173/?campus=demo-mini. It shows the campus name from branding, `Buildings: 2, Nodes: 22`, and the list of available campuses.

Optional: `cp backend/.env.example backend/.env` to change PORT, DEV_MODE (defaults to on) or CAMPUS_ID (the default pack, `demo-mini`).

## Checks (from `backend/`)
```bash
python tools/validate_campus.py demo-mini   # one pack: graph/contract checks + statistics (no id = all packs)
python -m unittest discover tests          # API smoke tests + campus tool tests
```

## API examples

> Windows PowerShell: use `curl.exe` instead of `curl` (PowerShell aliases `curl` to Invoke-WebRequest). For JSON bodies, run these in Git Bash, or save the body to a file and pass `--data-binary "@body.json"`. On Windows, non-ASCII text (中文) passed inline on the command line can get mangled; put such bodies in a UTF-8 file and use `--data-binary @file`.

Every endpoint accepts an optional `?campus=<id>` (default: `CAMPUS_ID`). An unknown id returns `404 {"code": "unknown_campus"}`.

```bash
# List campus packs
curl http://localhost:5000/api/campuses

# Full campus data + branding
curl "http://localhost:5000/api/campus?campus=demo-mini"

# Campus logo
curl -o logo.png "http://localhost:5000/api/campus/logo?campus=demo-mini"

# Locate from a photo
curl -F "image=@photo.jpg" "http://localhost:5000/api/locate?campus=demo-mini"

# Locate from a text description
curl -X POST "http://localhost:5000/api/locate?campus=demo-mini" -H "Content-Type: application/json" -d '{"text": "I am next to a red fountain", "lang": "en"}'

# Parse a destination
curl -X POST "http://localhost:5000/api/destination?campus=demo-mini" -H "Content-Type: application/json" -d '{"text": "我要去拿包裹，我坐轮椅", "lang": "zh", "current_node": "OUT_L01"}'

# Route to a node (accessible=true avoids stairs)
curl -X POST "http://localhost:5000/api/route?campus=demo-mini" -H "Content-Type: application/json" -d '{"from": "OUT_L01", "to": "B1_1_109", "accessible": false, "lang": "zh"}'

# Route to the nearest node of a category
curl -X POST "http://localhost:5000/api/route?campus=demo-mini" -H "Content-Type: application/json" -d '{"from": "OUT_L01", "to_category": "toilet", "accessible": true, "lang": "en"}'

# Speech to text
curl -F "audio=@speech.webm" "http://localhost:5000/api/speech?campus=demo-mini"

# Landmark reference screenshot (404 until one has been uploaded)
curl -O "http://localhost:5000/api/refs/L01/0.png?campus=demo-mini"

# DEV_MODE: upload a screenshot (split = ref | test | sign)
curl -F "landmark_id=L01" -F "split=ref" -F "image=@shot.png" "http://localhost:5000/api/dev/ref_upload?campus=demo-mini"

# DEV_MODE: list test screenshots
curl "http://localhost:5000/api/dev/test_images?campus=demo-mini"

# Unknown campus -> 404 unknown_campus
curl "http://localhost:5000/api/campus?campus=nope"
```

Errors always look like `{"error": "message", "code": "error_code"}`.

## Generated packs

`xmum-demo` (fictional XMUM layout) and `sample-uni` (small generic school, en + ms) are generated from YAML specs:

```bash
cd backend
python tools/generate_campus.py xmum-demo   # spec: tools/specs/xmum-demo.yaml -> campuses/xmum-demo/
python tools/validate_campus.py xmum-demo
python tools/plot_campus.py xmum-demo       # PNGs in campuses/xmum-demo/plots/
```

Each pack's `campus_summary.md` lists every landmark and room with its node_id.

## Adding a school

The easiest way: copy `backend/tools/specs/sample-uni.yaml` to `<id>.yaml`, edit it, and run the three commands above. Or by hand:

1. Create `backend/campuses/<id>/` with `campus.json` (format in [CLAUDE.md](CLAUDE.md)) and `branding.json`, for example:
   ```json
   {"name": {"zh": "...", "en": "...", "ms": "..."}, "short_name": "...", "primary_color": "#1e6fd9",
    "logo": "logo.png", "languages": ["zh", "en", "ms"], "default_language": "en", "walking_speed_mps": 1.2}
   ```
   Optional folders/files: `logo.png`, `landmark_refs/`, `test/`, `test_signs/`, `models/`, `plots/`, `campus_summary.md`.
2. Check it: `python backend/tools/validate_campus.py <id>`
3. Restart the backend. The pack appears in `/api/campuses` and at http://localhost:5173/?campus=<id>.
   To make it the default, set `CAMPUS_ID=<id>` in `backend/.env`.

## Layout
```
backend/   Flask app: api/ (one blueprint per endpoint), services/ (logic + mocks), campuses/<id>/ (campus packs), data/ (shared files), tools/, tests/, eval/
frontend/  React + Vite: src/api.js (all API calls), src/store.js (zustand), src/i18n.js, src/components/{scene,ui}, src/voice
```
