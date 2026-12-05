"""Development tools (DEV_MODE=1 or a logged-in admin): capture reference / test / door-sign images."""
import time

from flask import Blueprint, jsonify, request

from api import ApiError, campus_file_url, get_request_campus
from api.campus import list_images
from api.uploads import read_image
from services.auth import dev_or_admin_required

bp = Blueprint("dev", __name__)

SPLIT_FOLDERS = {"ref": "landmark_refs", "test": "test", "sign": "test_signs"}


@bp.post("/dev/ref_upload")
@dev_or_admin_required
def ref_upload():
    campus = get_request_campus()
    split = request.form.get("split", "ref")
    if split not in SPLIT_FOLDERS:
        raise ApiError("bad_request", "'split' must be ref, test or sign.", 400)
    if split == "sign":
        # door signs are stored per node: test_signs/<node_id>/
        target_id = request.form.get("node_id") or request.form.get("landmark_id") or ""
        if target_id not in campus.nodes:
            raise ApiError("unknown_node", f"Unknown node '{target_id}'.", 404)
    else:
        target_id = request.form.get("landmark_id") or ""
        if target_id not in campus.landmarks_by_id:
            raise ApiError("unknown_landmark", f"Unknown landmark '{target_id}'.", 404)

    data, kind = read_image(request.files.get("image"))
    folder = campus.pack_dir / SPLIT_FOLDERS[split] / target_id
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{int(time.time() * 1000)}.{kind}"
    (folder / name).write_bytes(data)
    rel = f"{SPLIT_FOLDERS[split]}/{target_id}/{name}"
    return jsonify({"saved": rel, "url": campus_file_url(campus, "image", rel)}), 201


@bp.get("/dev/test_images")
@dev_or_admin_required
def test_images():
    campus = get_request_campus()
    result = []
    for lm in campus.landmarks:
        for name in list_images(campus.pack_dir / "test" / lm["id"]):
            result.append({"url": campus_file_url(campus, "image", f"test/{lm['id']}/{name}"), "landmark_id": lm["id"]})
    return jsonify(result)
