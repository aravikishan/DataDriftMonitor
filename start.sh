#!/usr/bin/env bash
# DataDriftMonitor -- start script
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Create virtual environment if it doesn't exist
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
source venv/bin/activate

# Install dependencies
echo "Installing dependencies..."
pip install -q -r requirements.txt

# Create instance directory
mkdir -p instance

# Start the application
echo "Starting DataDriftMonitor on port 8038..."
exec uvicorn app:app --host 0.0.0.0 --port 8038 --reload
