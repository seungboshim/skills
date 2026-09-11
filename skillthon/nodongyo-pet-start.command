#!/bin/zsh
set -e

script_dir="${0:A:h}"
port="8766"
cd "$script_dir"

python3 -m http.server "$port" --bind 127.0.0.1 >/tmp/nodongyo-pet-server.log 2>&1 &
server_pid=$!

cleanup() {
  kill "$server_pid" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

sleep 1
open "http://127.0.0.1:${port}/nodongyo-pet-prototype.html"
wait "$server_pid"
