# Geo-Enabled Points-of-Interest API

A multi-tenant REST API and map UI for finding points of interest within a radius. Django 5, Django REST Framework, GeoDjango, PostgreSQL 15 + PostGIS 3.

<p align="center">
  <img src="docs/ui-map.png" alt="Map UI: a 1 km restaurant search around UCF, with the searched radius outlined and every result inside it" width="900"/>
</p>

## What it does

- **Radius search on a geography column.** An index-backed `ST_DWithin` on `geography(Point, 4326)`, so the radius is in meters and the GIST index does the narrowing. Results include distance and filter by category and minimum rating.
- **Multi-tenant.** Each tenant has an API key and its own POIs. Every query starts from the caller's tenant, so another tenant's rows cannot be read, changed, counted or searched. The tenant comes from the key, never the request body.
- **Generated OpenAPI docs** at `/api/docs/`, with the bearer scheme documented.

## Run it

Needs Docker.

```bash
docker compose up -d                                        # Postgres + PostGIS, Django on :8000
docker compose exec web python manage.py create_tenant acme   # prints acme's API key
docker compose exec web python manage.py load_sample_data --tenant acme   # sample POIs around NYC

curl -H "Authorization: Bearer <key>" \
  "http://localhost:8000/api/pois/pois/?lat=40.7580&lng=-74.0060&radius_km=5"
```

Map UI: `http://localhost:8000/` (paste the key into the form) · API docs: `http://localhost:8000/api/docs/`

<p align="center">
  <img src="docs/ui-results.png" alt="Result cards with distance, rating and address" width="900"/>
</p>

## API

All `/api/pois/` routes need `Authorization: Bearer <key>` (or `X-API-Key`). A missing, wrong or deactivated key is a 401.

| Endpoint | Method | Description |
|---|---|---|
| `/api/pois/pois/` | GET | Radius search (`lat`, `lng`, `radius_km`; optional `category`, `min_rating`) |
| `/api/pois/` | GET / POST | List or create POIs |
| `/api/pois/{id}/` | GET / PUT / PATCH / DELETE | One POI (404 if it belongs to another tenant) |
| `/api/pois/categories/` | GET | Categories |
| `/api/pois/stats/` | GET | Statistics for the tenant's POIs |
| `/health/`, `/health/ready/` | GET | Liveness and readiness (no key) |
| `/api/docs/` | GET | OpenAPI documentation (no key) |

## Design notes

- **Geography, not geometry.** A 4326 *geometry* makes `ST_DWithin` distances degrees, the most common radius-search bug.
- **Tenant scoping in one place.** The viewset's `get_queryset` filters by tenant, and search, stats, detail routes and writes all go through it. Responses are cached per tenant: the search cache varies on the key, and the list cache key includes the tenant id. Both are covered by tests.
- **Upgrading an existing database.** Migration `0003` creates the tenant table and moves existing rows to a `default` tenant, so nothing is lost.
- **Where the time goes.** On a 100k-row dataset the GIST scan takes about 3 ms; computing exact geodesic distances for the matching rows to return the nearest 100 takes most of the query. Ordering by the KNN operator didn't help.
- `scripts/bench.sh` (wrk) reproduces load tests; it needs `API_KEY` set to a tenant key. Seed a large dataset with `generate_random_pois --count 100000 --radius-km 50 --tenant bench`.

## Layout

| Path | What is there |
|---|---|
| `pois/` | Models (`Tenant`, `PointOfInterest`), views, tenant auth, seed commands, migrations |
| `geoapi/` | Django settings and URL config |
| `templates/` | The map UI |
| `scripts/` | wrk benchmark |

## Tests

```bash
docker compose exec web python -m pytest -q
```

Covers models and spatial queries, radius search and filters (including a regression test that a point 50 km away is not returned by a 5 km search), validation, health checks, and tenant isolation: no/wrong/inactive key, own-rows-only for list, search and stats, 404 on another tenant's POI for read, update and delete, writes owned by the caller, and no cross-tenant cache hits. CI runs the suite against PostGIS.

## Stack

Python 3.12, Django 5, Django REST Framework, GeoDjango, PostgreSQL 15 + PostGIS 3, Gunicorn, Docker Compose, GitHub Actions · MIT licensed
