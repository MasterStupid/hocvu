#!/bin/bash
# Start HocVu AI Server (RAG + Voice Assistant) on Linux/Mac
set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

export HV_SEMANTIC="${HV_SEMANTIC:-0}"
export HV_STORAGE_BACKEND="${HV_STORAGE_BACKEND:-local}"

if [ -z "$HV_UI_DIR" ] && [ -f "$SCRIPT_DIR/artifacts/hocvu/dist/public/index.html" ]; then
  export HV_UI_DIR="$SCRIPT_DIR/artifacts/hocvu/dist/public"
fi

# manage.py provisions a local-only token (saved to data/.local_admin_token, 0600)
# when HV_API_TOKEN is unset or empty and binding to localhost.
exec python3 manage.py serve "$@"
