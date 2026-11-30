#!/bin/sh
set -eu

squid -N -f /opt/renderer/squid.conf &
proxy_pid=$!
trap 'kill "$proxy_pid" "$server_pid" 2>/dev/null || true' TERM INT
python /opt/renderer/server.py &
server_pid=$!
wait "$server_pid"
