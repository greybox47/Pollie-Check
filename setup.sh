#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

echo ""
echo "Pollie Check setup"
echo "=================="
echo ""

if ! command -v node >/dev/null 2>&1; then
  echo "Node.js was not found."
  echo "Install Node.js LTS from https://nodejs.org/ then run this script again."
  exit 1
fi

echo "Node: $(node -v)"
echo "npm:  $(npm -v)"
echo ""
echo "Installing dependencies (first run can take a minute)..."
npm install

echo ""
echo "Setup complete."
echo "Next: run  ./run.sh"
echo ""
