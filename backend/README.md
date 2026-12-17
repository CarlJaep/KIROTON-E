# FitMirror Backend (FastAPI)

Spec: `.kiro/specs/fitmirror/` (design.md > Backend API, requirements.md 9~11). Task 3 and Task 9 (M3).

## Run (Windows PowerShell)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy ..\.env.example ..\.env        # repo root .env; FITMIRROR_* values below
.\.venv\Scripts\python.exe run.py   # http://127.0.0.1:8000  (docs: /docs)
.\.venv\Scripts\python.exe -m pytest -q
```
The Vite dev server proxies `/api` and `/static` to port 8000. CORS also allows `localhost:5173/3000` (`FITMIRROR_CORS_ORIGINS` to change).

## Environment (root `.env`)
| Variable | Default | Meaning |
|---|---|---|
| `FITMIRROR_BODY` / `_GARMENT` / `_RECOMMEND` | `real` / `real` / `mock` | `mock` or `real`, independent per module |
| `FITMIRROR_HOST`, `FITMIRROR_PORT` | `127.0.0.1`, `8000` | used by `run.py` |
| `FITMIRROR_TMP_DIR` | `backend/storage/tmp` | per-client temp files, wiped at server start |
| `FITMIRROR_MAX_UPLOAD_MB` | `10` | upload limit (optional) |
| `FITMIRROR_CORS_ORIGINS` | localhost 5173/3000 | comma separated (optional) |

If `real` is set but the module cannot be imported, `/api/health` shows `mock`. A failed real garment request returns `garment_generation_failed` instead of displaying the demo T-shirt as a generated result. Explicit mock mode remains available.

## Module interfaces (called only through these)
| Mode `real` imports | Signature |
|---|---|
| `integration.body_adapter.generate_body_model` | `(person_image_path: str \| None, height_m: float \| None) -> dict` with `model_path, measurements{height,shoulder_width,chest,torso_length} (cm), source, elapsed_ms, is_mock` |
| `integration.garment_adapter.generate_garment_model` | `(clothing_image_path: str, size_chart: dict \| None) -> dict` with `model_path, size_source, elapsed_ms, is_mock` |
| `ai.recommendation.recommend_clothes` | `(preferences: dict, top_k: int = 5) -> list[dict]` with `id, name, category, image_path, rank, match_score, component_scores, reasons` |

Errors: raise any exception with `.code` and `.message`. These codes become 4xx: `height_out_of_range`, `no_person`, `multiple_persons`, `unsupported_category`, `size_out_of_range` (422), `insufficient_input`, `invalid_image` (400). Anything else becomes 502 `module_error` (details are never sent to the client).
The body and garment adapters receive unique per-request generation directories when supported. These directories are deleted after the model is copied, so photo-derived masks and landmarks never persist.
A returned `model_path` must be an existing `.glb`; the backend copies it into `FITMIRROR_TMP_DIR/{client_id}/models/` and serves it.

## Error format (all errors)
```json
{"code": "invalid_image", "message": "'photo'는 올바른 이미지가 아닙니다."}
```
| HTTP | code |
|---|---|
| 400 | `empty_file`, `invalid_image`, `insufficient_input` |
| 404 | `not_found`, `catalog_not_found` |
| 413 | `file_too_large` |
| 415 | `unsupported_format` (JPEG/PNG/WEBP only) |
| 422 | `invalid_request`, `height_out_of_range`, `size_out_of_range`, `no_person`, `multiple_persons`, `unsupported_category` |
| 502 / 500 | `module_error` / `internal_error` |

## API
### GET /api/health
```json
{"status":"ok","version":"0.2.0","providers":{"body":"mock","garment":"mock","recommend":"mock"}}
```

### GET /api/clothes?category=short_sleeve_tee
Returns a JSON array. Uses `data/clothes/catalog.json` when present, otherwise a bundled sample catalog. `image_path`, `glb_path`, `embedding` are not exposed.
```json
[{"id":"ts_001","name":"Basic Cotton Tee","category":"short_sleeve_tee","color":"white","style":"casual",
  "fit":"regular","occasion":"daily","image_url":"/static/clothes/ts_001.jpg",
  "size_chart":{"total_length":70,"shoulder_width":46,"chest_width":52,"sleeve_length":22},
  "source_url":"https://example.com/sample","license_note":"sample data (mock)"}]
```

### POST /api/body  (multipart/form-data)
Fields: `photo` (optional frontal full-body file; omit for the standard avatar), `height` (optional, **meters** 1.45~2.05), `client_id` (optional). Add `side_photos` up to twice and `back_photo` once to use additional views of the same person.
```json
{"model_url":"/static/mock/body.glb",
 "measurements":{"height":175.0,"shoulder_width":43.8,"chest":96.3,"torso_length":62.1},
 "source":"prebaked","elapsed_ms":5,"is_mock":true,"client_id":"9f3c...","fallback_reason":null}
```
`measurements` are approximate; torso dimensions use the fitted silhouette where available. `fallback_reason` is a code only (e.g. `tool_python_missing`, `blender_not_found`, `tool_timeout`, `tool_failed`); details are dropped because they may contain tool output.
The photo is deleted when processing ends, on success and on failure. `client_id` is generated when not sent; pass it back to `/api/reset`.

### POST /api/garment
Catalog: `application/json`
```json
{"catalog_id":"ts_001"}
```
Upload: `multipart/form-data` with `image` (file) or `catalog_id`, `size_chart` (optional JSON string, cm, e.g. `{"total_length":70}`), `client_id` (optional). For a personalized fit, send the same `body_photo`, `side_photos`, `back_photo`, and `height` used in the body request. The garment is generated on that same body geometry.
```json
{"model_url":"/static/mock/tshirt.glb","size_source":"chart","preview_url":"/static/clothes/ts_001.jpg","elapsed_ms":5,"is_mock":true,"source":"prebaked","fallback_reason":null}
```

### POST /api/recommend  (application/json)
All fields optional at the API level; the module needs at least one of style/color/fit/occasion (else 400 `insufficient_input`). `height` in cm (100~250). At most 5 items.
```json
{"category":"short_sleeve_tee","color":"white","style":"casual","fit":"regular","occasion":"daily","height":175}
```
```json
{"items":[{"id":"ts_001","name":"Basic Cotton Tee","category":"short_sleeve_tee","image_url":"/static/clothes/ts_001.jpg",
 "rank":1,"match_score":100.0,"component_scores":{"style":100.0,"color":100.0},
 "reasons":["선호 style 'casual' 일치","선호 color 'white' 일치"]}],"is_mock":true}
```

### POST /api/reset
Body `{"client_id":"9f3c..."}` deletes that client's generated files. Without a body or `client_id`, all temp files are deleted (single local user).
```json
{"deleted":true}
```

### GET /static/{path}
`/static/mock/*.glb` (models/outfit-v1), `/static/body/{client_id}/*.glb`, `/static/garments/*.glb` (data/garments_glb), `/static/garments/upload/{client_id}/*.glb`, `/static/clothes/*` (data/clothes/images). Anything else is 404.

## Mock assets
Mock returns `models/outfit-v1/{body,tshirt}.glb` (exists on `origin/codex/starfall-3d`, not yet on `main`). Until it is merged, the backend uses a local copy in `backend/storage/mock/` (git-ignored). Copy it with:
```powershell
mkdir backend\storage\mock; foreach($n in 'body','tshirt','outfit'){ cmd /c "git show origin/codex/starfall-3d:models/outfit-v1/$n.glb > backend\storage\mock\$n.glb" }
```

## Privacy
Photos and generated models only live in `FITMIRROR_TMP_DIR/{client_id}/`. Logs contain no photo data, file names or measurements. Nothing is sent to external servers.
