#!/bin/sh
# (Re)start the built site on http://localhost:3000, detached. Build first: cd web && npm run build
cd "$(dirname "$0")/../../web" || exit 1
pid=$(lsof -tnP -iTCP:3000 -sTCP:LISTEN)
[ -n "$pid" ] && kill "$pid" && sleep 1
nohup npx next start -H 127.0.0.1 -p 3000 > ../data/logs/web.log 2>&1 &
