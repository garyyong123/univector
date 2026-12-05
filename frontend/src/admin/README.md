# src/admin/ — admin console (Prompt 9)

`admin-main.js` currently shows a login form, "no permission" for normal users and the list of all
campuses. Prompt 9 adds here: create universities and campuses, import campus packs, publish /
unpublish, set the default campus, and uploading a campus cover image (`api.uploadCover`).

Permissions are enforced by the backend (`@admin_required` on `/api/admin/*`); this UI only hides things.
