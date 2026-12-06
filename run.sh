#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -d node_modules ]; then
  echo "Dependencies missing. Run ./setup.sh first."
  exit 1
fi

echo ""
echo "Starting Pollie Check..."
echo "When ready, open the Local address shown below (usually http://localhost:5183)."
echo "Press Ctrl+C to stop."
echo ""
npm run dev
