#!/usr/bin/env bash
# Reproduce the README benchmark. Requires wrk (brew install wrk / apt install wrk).
#
#   docker compose -f docker-compose.yml -f docker-compose.gunicorn.yml up -d --build   # Gunicorn, DEBUG off
#   docker compose exec web python manage.py generate_random_pois --count 100000 --radius-km 50
#   docker compose exec web python manage.py create_tenant bench   # prints the API key
#   API_KEY=<key> ./scripts/bench.sh   (generate_random_pois --tenant bench loads data under that tenant)
#
# Two cases per radius:
#   uncached  every request uses a different random center within ~2 km of Times Square, so each one misses the
#             5-minute response cache and runs the spatial query (ST_DWithin + distance sort)
#   cached    the same URL every time, so after the first request it is served from the response cache
set -euo pipefail
BASE=${BASE:-http://localhost:8000}
DURATION=${DURATION:-30s}
API_KEY=${API_KEY:?set API_KEY to a tenant key (manage.py create_tenant)}
export API_KEY
HERE=$(cd "$(dirname "$0")" && pwd)

for R in 5 40; do
  echo "== radius_km=$R, uncached =="
  RADIUS_KM=$R wrk -t4 -c10 -d"$DURATION" --latency -s "$HERE/random_center.lua" "$BASE"
  echo "== radius_km=$R, cached =="
  wrk -t4 -c10 -d"$DURATION" --latency -H "Authorization: Bearer $API_KEY" "$BASE/api/pois/pois/?lat=40.7580&lng=-74.0060&radius_km=$R"
done
