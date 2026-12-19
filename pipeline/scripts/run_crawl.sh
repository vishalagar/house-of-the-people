#!/bin/sh
# Crawl the remaining English sittings, newest Lok Sabha first, and refresh the site's data after
# each Lok Sabha and every two hours. Resumable: finished files are skipped.
# Start: nohup nice -n 10 caffeinate -i pipeline/scripts/run_crawl.sh >/dev/null 2>&1 &
# Stop:  pkill -f run_crawl.sh; pkill -INT -f "bin/atlas"
cd "$(dirname "$0")/.." || exit 1
LOGS=../data/logs
LOCK=$LOGS/publish.lock

publish() {
  mkdir "$LOCK" 2>/dev/null || return 0  # another refresh is running
  { uv run atlas publish-site && uv run --extra topics atlas topics && uv run atlas publish-site; } \
    >> $LOGS/publish.log 2>&1
  # The site only knows the data files that existed when it started: restart it if it is up.
  lsof -tnP -iTCP:3000 -sTCP:LISTEN >/dev/null && scripts/serve_site.sh
  rmdir "$LOCK"
}

rmdir "$LOCK" 2>/dev/null
(while sleep 7200; do publish; done) &
timer=$!
trap 'kill $timer 2>/dev/null' EXIT
trap 'exit 1' INT TERM
for ls in ${LOK_SABHAS:-13 12 11 10}; do
  uv run atlas stream --collection original --lok-sabha "$ls" --from-date 1991-06-01 --workers 2 \
    >> $LOGS/stream_2000_2026.log 2>&1 || exit 1
  publish
done
