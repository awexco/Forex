#!/usr/bin/env bash
# tg-sync setup helper for externally-managed environments

set -e

echo "🔧 tg-sync setup helper"
echo ""

# Check if Python3 exists
if ! command -v python3 &> /dev/null; then
    echo "❌ Python3 is not installed. Please install Python 3.10+."
    exit 1
fi

# Check if venv module exists
if ! python3 -c "import venv" 2>/dev/null; then
    echo "❌ Python venv module not found. Install with: sudo apt install python3-venv"
    exit 1
fi

# Create virtual environment if it doesn't exist
if [ ! -d ".venv" ]; then
    echo "✅ Creating virtual environment..."
    python3 -m venv .venv
else
    echo "✅ Virtual environment already exists."
fi

# Activate venv
source .venv/bin/activate

# Install dependencies
echo "📦 Installing dependencies..."
pip install --upgrade pip
pip install -e .

echo ""
echo "✅ Setup complete!"
echo ""
echo "Next steps:"
echo "  tg-sync setup  # Login to Telegram"
echo "  tg-sync web    # Start web UI"
echo ""
