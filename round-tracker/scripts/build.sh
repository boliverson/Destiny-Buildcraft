#!/usr/bin/env bash
set -euo pipefail

project_root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
dist_root="$project_root/dist"

rm -rf "$dist_root"
mkdir -p "$dist_root/server" "$dist_root/.openai"
{
  sed -e '/^import.*artifact-sockets.*;$/d' -e 's/^export //' "$project_root/worker/artifact-sockets.js" "$project_root/worker/rounds.js" "$project_root/worker/rounds-ui.js"
  sed '/^import.*"\.\/rounds.*\.js";$/d' "$project_root/worker/index.js"
} > "$dist_root/server/index.js"
cp "$project_root/.openai/hosting.json" "$dist_root/.openai/hosting.json"

echo "Built $dist_root"
