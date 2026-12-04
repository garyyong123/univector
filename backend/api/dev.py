"""DEV_MODE-only helpers for collecting landmark screenshots into a campus pack.

Files are saved as (inside backend/campuses/<campus_id>/):
  split=ref  -> landmark_refs/<landmark_id>/<n>.png
  split=test -> test/<landmark_id>__<n>.png
  split=sign -> test_signs/<landmark_id>__<n>.png
"""
from flask import Blueprint, jsonify, request, send_from_directory

import config
from api import error, get_request_campus

bp = Blueprint("dev", __name__)


@bp.before_request
def require_dev_mode():
    if not config.DEV_MODE:
        return error("Dev endpoints are disabled (set DEV_MODE=1)", "dev_disabled", 404)


def _split_dirs(campus):
    return {"test": campus.test_dir, "sign": campus.test_signs_dir}


def _next_index(folder, prefix):
    existing = [p.stem for p in folder.glob(f"{prefix}*.png")]
    nums = [int(s[len(prefix):]) for s in existing if s[len(prefix):].isdigit()]
    return max(nums, default=-1) + 1


@bp.post("/dev/ref_upload")
def ref_upload():
    campus = get_request_campus()
    landmark_id = request.form.get("landmark_id", "")
    split = request.form.get("split", "ref")
    f = request.files.get("image")
    if not campus.has_landmark(landmark_id):
        return error(f"Unknown landmark: {landmark_id}", "unknown_landmark", 404)
    if split not in ("ref", "test", "sign"):
        return error("split must be ref|test|sign", "bad_split")
    if f is None:
        return error("multipart field 'image' is required", "missing_image")

    if split == "ref":
        folder, prefix = campus.refs_dir / landmark_id, ""
    else:
        folder, prefix = _split_dirs(campus)[split], f"{landmark_id}__"
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{prefix}{_next_index(folder, prefix)}.png"
    f.save(folder / name)

    if split == "ref":
        url = f"/api/refs/{landmark_id}/{name}?campus={campus.id}"
    else:
        url = f"/api/dev/test_images/{split}/{name}?campus={campus.id}"
    return jsonify({"saved": True, "url": url, "landmark_id": landmark_id, "split": split}), 201


@bp.get("/dev/test_images")
def list_test_images():
    campus = get_request_campus()
    out = []
    for split, folder in _split_dirs(campus).items():
        for p in sorted(folder.glob("*__*.png")) if folder.exists() else []:
            out.append({"url": f"/api/dev/test_images/{split}/{p.name}?campus={campus.id}",
                        "landmark_id": p.stem.split("__")[0]})
    return jsonify(out)


@bp.get("/dev/test_images/<split>/<path:filename>")
def get_test_image(split, filename):
    campus = get_request_campus()
    folder = _split_dirs(campus).get(split)
    if folder is None:
        return error("split must be test|sign", "bad_split", 404)
    return send_from_directory(folder, filename)
