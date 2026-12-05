# Database schema — `campus3d`

> **Reference design only — the current schema wins everywhere.** The tables the code
> uses are defined in `backend/db/models.py` (generated: `backend/db/schema.sql`;
> summary in `CLAUDE.md` → "MySQL tables"). Wherever this design differs from the
> current schema, follow the current schema. Do **not** create or alter tables by hand
> from this document: tables are created and upgraded only by
> `python backend/tools/init_db.py`, and campus data is loaded only by
> `import_campus.py`. Section 13 lists every difference and what is used instead.

| | |
|---|---|
| Database | `campus3d` |
| DBMS | MySQL / MariaDB (XAMPP) |
| Storage engine | InnoDB |
| Character set | utf8mb4 |

The database contains 12 core tables and 2 optional tables (the optional tables are not described in this document yet).

## 1. `universities`

Stores university information.

| Attribute | Data type | Description |
|---|---|---|
| university_id | INT AUTO_INCREMENT | Primary key |
| name | VARCHAR(150) | University name |
| short_name | VARCHAR(50) | University abbreviation |
| country | VARCHAR(100) | Country |
| state | VARCHAR(100) | State |
| description | TEXT | University description |
| logo_path | VARCHAR(255) | Logo file path |
| website | VARCHAR(255) | Official website |
| created_at | TIMESTAMP | Creation date |
| updated_at | TIMESTAMP | Last updated date |

## 2. `campuses`

Stores individual campus information.

| Attribute | Data type | Description |
|---|---|---|
| campus_id | INT AUTO_INCREMENT | Primary key |
| university_id | INT | Foreign key → `universities` |
| campus_name | VARCHAR(150) | Campus name |
| location | VARCHAR(255) | General location |
| address | TEXT | Full address |
| description | TEXT | Campus description |
| latitude | DECIMAL(10,7) | GPS latitude |
| longitude | DECIMAL(10,7) | GPS longitude |
| thumbnail_path | VARCHAR(255) | Campus preview image |
| model_path | VARCHAR(255) | GLB model file path |
| map_center_x | FLOAT | Default camera center X |
| map_center_y | FLOAT | Default camera center Y |
| map_center_z | FLOAT | Default camera center Z |
| default_zoom | FLOAT | Default camera zoom |
| default_camera_x | FLOAT | Default camera position X |
| default_camera_y | FLOAT | Default camera position Y |
| default_camera_z | FLOAT | Default camera position Z |
| status | ENUM('draft','published','archived') | Campus status |
| created_at | TIMESTAMP | Creation date |
| updated_at | TIMESTAMP | Last updated date |

## 3. `users`

Stores registered user accounts.

| Attribute | Data type | Description |
|---|---|---|
| user_id | INT AUTO_INCREMENT | Primary key |
| username | VARCHAR(100) | Username |
| email | VARCHAR(150) | Unique email |
| password_hash | VARCHAR(255) | Hashed password |
| profile_image | VARCHAR(255) | Profile image path |
| role | ENUM('user','admin') | User role |
| account_status | ENUM('active','inactive','suspended') | Account status |
| created_at | TIMESTAMP | Registration date |
| updated_at | TIMESTAMP | Last updated date |

## 4. `location_categories`

Stores categories for buildings and facilities.

| Attribute | Data type | Description |
|---|---|---|
| category_id | INT AUTO_INCREMENT | Primary key |
| category_name | VARCHAR(100) | Category name |
| category_type | ENUM('building','facility') | Category type |
| description | TEXT | Category description |
| icon | VARCHAR(100) | Icon name or path |

## 5. `buildings`

Stores campus building information and 3D model coordinates.

| Attribute | Data type | Description |
|---|---|---|
| building_id | INT AUTO_INCREMENT | Primary key |
| campus_id | INT | Foreign key → `campuses` |
| category_id | INT | Foreign key → `location_categories` |
| building_code | VARCHAR(50) | Building code |
| building_name | VARCHAR(150) | Building name |
| description | TEXT | Building description |
| model_path | VARCHAR(255) | Building model path, if separate |
| thumbnail_path | VARCHAR(255) | Building image path |
| position_x | FLOAT | 3D position X |
| position_y | FLOAT | 3D position Y |
| position_z | FLOAT | 3D position Z |
| rotation_x | FLOAT | 3D rotation X |
| rotation_y | FLOAT | 3D rotation Y |
| rotation_z | FLOAT | 3D rotation Z |
| scale_x | FLOAT | 3D scale X |
| scale_y | FLOAT | 3D scale Y |
| scale_z | FLOAT | 3D scale Z |
| building_height | FLOAT | Building height |
| total_floors | INT | Number of floors |
| latitude | DECIMAL(10,7) | GPS latitude |
| longitude | DECIMAL(10,7) | GPS longitude |
| is_accessible | BOOLEAN | Accessibility status |
| is_active | BOOLEAN | Active status |
| created_at | TIMESTAMP | Creation date |
| updated_at | TIMESTAMP | Last updated date |

## 6. `facilities`

Stores facilities located around the campus or inside buildings.

| Attribute | Data type | Description |
|---|---|---|
| facility_id | INT AUTO_INCREMENT | Primary key |
| campus_id | INT | Foreign key → `campuses` |
| building_id | INT NULL | Foreign key → `buildings` |
| category_id | INT | Foreign key → `location_categories` |
| route_node_id | INT NULL | Foreign key → `route_nodes` |
| facility_name | VARCHAR(150) | Facility name |
| description | TEXT | Facility description |
| floor_number | VARCHAR(20) | Floor location |
| position_x | FLOAT | 3D position X |
| position_y | FLOAT | 3D position Y |
| position_z | FLOAT | 3D position Z |
| latitude | DECIMAL(10,7) | GPS latitude |
| longitude | DECIMAL(10,7) | GPS longitude |
| opening_time | TIME | Opening time |
| closing_time | TIME | Closing time |
| contact_number | VARCHAR(30) | Contact number |
| website | VARCHAR(255) | Website |
| is_active | BOOLEAN | Active status |
| created_at | TIMESTAMP | Creation date |
| updated_at | TIMESTAMP | Last updated date |

## 7. `route_nodes`

Stores navigation points used to construct walking routes.

| Attribute | Data type | Description |
|---|---|---|
| node_id | INT AUTO_INCREMENT | Primary key |
| campus_id | INT | Foreign key → `campuses` |
| building_id | INT NULL | Foreign key → `buildings` |
| node_name | VARCHAR(150) | Navigation point name |
| node_type | ENUM('entrance','junction','pathway','destination','transport') | Node type |
| position_x | FLOAT | 3D position X |
| position_y | FLOAT | 3D position Y |
| position_z | FLOAT | 3D position Z |
| is_accessible | BOOLEAN | Accessibility status |
| created_at | TIMESTAMP | Creation date |

## 8. `route_edges`

Stores connections between navigation points.

| Attribute | Data type | Description |
|---|---|---|
| edge_id | INT AUTO_INCREMENT | Primary key |
| campus_id | INT | Foreign key → `campuses` |
| start_node_id | INT | Foreign key → `route_nodes` |
| end_node_id | INT | Foreign key → `route_nodes` |
| distance_m | FLOAT | Distance in metres |
| is_bidirectional | BOOLEAN | Whether both directions are allowed |
| is_accessible | BOOLEAN | Accessibility status |
| is_active | BOOLEAN | Active status |
| pathway_type | ENUM('footpath','road','stairs','ramp','covered_walkway') | Pathway type |
| geometry_coordinates | LONGTEXT | Route geometry stored as JSON |
| created_at | TIMESTAMP | Creation date |

## 9. `favourites`

Stores locations saved by users.

| Attribute | Data type | Description |
|---|---|---|
| favourite_id | INT AUTO_INCREMENT | Primary key |
| user_id | INT | Foreign key → `users` |
| building_id | INT NULL | Foreign key → `buildings` |
| facility_id | INT NULL | Foreign key → `facilities` |
| created_at | TIMESTAMP | Date added |

Note: each favourite must reference either a building or a facility, not both.

## 10. `recent_activity`

Records users' recent activities.

| Attribute | Data type | Description |
|---|---|---|
| activity_id | INT AUTO_INCREMENT | Primary key |
| user_id | INT | Foreign key → `users` |
| campus_id | INT | Foreign key → `campuses` |
| building_id | INT NULL | Foreign key → `buildings` |
| facility_id | INT NULL | Foreign key → `facilities` |
| activity_type | ENUM('campus_view','building_view','facility_view','navigation') | Activity type |
| visited_at | TIMESTAMP | Activity date and time |

## 11. `recent_searches`

Stores users' previous search queries.

| Attribute | Data type | Description |
|---|---|---|
| search_id | INT AUTO_INCREMENT | Primary key |
| user_id | INT | Foreign key → `users` |
| campus_id | INT | Foreign key → `campuses` |
| search_query | VARCHAR(255) | Search keyword |
| searched_at | TIMESTAMP | Search date and time |

## 12. `user_settings`

Stores individual user preferences.

| Attribute | Data type | Description |
|---|---|---|
| setting_id | INT AUTO_INCREMENT | Primary key |
| user_id | INT | Foreign key → `users` (unique) |
| theme | ENUM('light','dark','system') | Interface theme |
| language | VARCHAR(20) | Preferred language |
| default_map_view | ENUM('2d','3d') | Default map view |
| show_building_labels | BOOLEAN | Display building labels |
| show_facilities | BOOLEAN | Display facilities |
| show_roads | BOOLEAN | Display roads |
| show_trees | BOOLEAN | Display trees |
| default_campus_id | INT NULL | Foreign key → `campuses` |
| updated_at | TIMESTAMP | Last updated date |

## 13. Differences from the current schema (current schema wins)

Everything below describes what the code uses **today**. Columns of this design that are
not in the current schema are ideas only; they are not in the database.

### General

| Topic | This design | Current schema (used) | Why it matters |
|---|---|---|---|
| Database name | `campus3d` | `univector` (from `DATABASE_URL` in `.env`) | Every teammate's `.env` points at `univector` |
| Tables | 12 (+2 optional) | 11: no `location_categories` | Categories are plain strings (see below) |
| User-facing text | `VARCHAR` / `TEXT`, one language | JSON `{zh, en, ms}` (names, descriptions, hints) | The app is trilingual; only the school's `branding.languages` are required |
| Categories | `location_categories` table + `category_id` FK | `category` string on buildings, nodes and facilities, mapped to 8 groups in `backend/services/categories.py` | Category buttons, `to_category` routing |
| Coordinates | `position_x/y/z`, latitude / longitude | Metres, x east, y north; `position_z = floor × 4`; no latitude / longitude | Routing and the 3D scene use metres only; there is no GPS |
| Timestamps | `created_at` + `updated_at` everywhere | `created_at` only on `campuses`, `users`, `recent_searches`, `recent_activity` | |

### Per table

| Table | Not in the current schema (design only) | In the current schema but missing here (required) |
|---|---|---|
| `universities` | `short_name`, `state`, `logo_path`, `website`, `created_at`, `updated_at` | — (short name and logo live in `campuses.branding`) |
| `campuses` | `address`, `latitude`, `longitude`, `map_center_x/y/z`, `default_zoom`, `default_camera_x/y/z`, `updated_at`; `thumbnail_path` is called `cover_image` | `slug` (unique; = pack folder and `?campus=`), `country`, `is_default`, `branding` JSON (colours, languages, walking speed, highlights); `description` is multilingual JSON |
| `users` | `profile_image`, `account_status`, `updated_at` | `username` is unique, 3–32 chars |
| `location_categories` | the whole table | — |
| `buildings` | `category_id`, `thumbnail_path`, `rotation_x/z`, `scale_x/y/z`, `total_floors`, `latitude`, `longitude`, `is_accessible`, `is_active`, `created_at`, `updated_at`; `building_height` is called `height_m`; `rotation_y` is called `rotation_deg` | `name` JSON, `category`, `footprint` JSON (≥ 3 points, counter-clockwise), `floors` JSON (e.g. `[-1, 0, 1]`), `floor_labels` JSON, `has_indoor`, `appearance`; `building_code` is unique per campus; `position_x/y/z` = footprint centroid |
| `facilities` | `category_id`, `position_x/y/z`, `latitude`, `longitude`, `opening_time` / `closing_time` (TIME), `contact_number`, `website`, `is_active`, `created_at`, `updated_at`; `floor_number` VARCHAR | `node_id` is required (`route_node_id` here); `category`, `room_number`, `floor` INT, `aliases` JSON, `operating_hours` free text (e.g. `"Mon-Fri 08:00-22:00"`), `contact` JSON `{phone, email, url}` |
| `route_nodes` | `node_name` VARCHAR, `is_accessible`, `created_at`; `node_type` values `pathway`, `destination`, `transport` | `node_key` (pack id such as `OUT_south_gate`, unique per campus), `type` with 8 values: `room, entrance, junction, stairs, lift, toilet, facility, outdoor`; `floor` INT; `name` JSON, `aliases`, `category`, `room_number`, `is_start_point` |
| `route_edges` | `is_bidirectional`, `is_active`, `pathway_type`, `created_at`; `geometry_coordinates` is called `points` (JSON) | `kind`: `walk, stairs, lift, door`; `accessible`; `hint` JSON (step text such as "up the ramp") |
| `favourites` | `created_at` | `campus_id` |
| `recent_activity` | `activity_type`; `visited_at` is called `created_at` | — |
| `recent_searches` | `searched_at` is called `created_at` | `search_query` is up to 500 chars |
| `user_settings` | `default_map_view`, `show_building_labels`, `show_facilities`, `show_roads`, `show_trees`, `default_campus_id`, `updated_at`; theme value `system` | `accessible_default` (used by `/api/me/settings`); `theme` is `dark` or `light` |

### Rules of the current schema this design does not show

- **Floors:** a node's `floor` must be one of its building's `floors`; outdoor nodes use floor 0. Different floors connect **only** through `stairs` or `lift` edges.
- **Indoor / outdoor:** indoor nodes (`building` set) and outdoor nodes (`building` null) connect **only** through `door` edges.
- **Accessibility** is a property of **edges** (`accessible = false` for stairs and steps), not of nodes. Accessible routing skips those edges.
- **Edges are undirected**; there are no one-way paths.
- **Facilities rows** are created on import for every `room` or `facility` node that has a `category`.
- **Start points:** `is_start_point` marks "common starting points". The user always picks the start by hand; the app never locates the user (latitude / longitude would only ever describe the campus, never the user).
