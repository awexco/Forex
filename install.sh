#!/bin/bash
# tg-sync installer

set -e
cd /root/.openclaw/workspace

echo "=== tg-sync Installer ==="
echo ""

# Check Python
if ! command -v python3 &> /dev/null; then
    echo "Installing Python..."
    sudo apt update && sudo apt install -y python3 python3-venv python3-pip
fi

# Create venv
if [ ! -d ".venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv .venv
fi

# Activate and install
echo "Installing dependencies..."
. .venv/bin/activate
pip install -e .

# Create wrapper
echo "Creating tg-sync command..."
sudo tee /usr/local/bin/tg-sync > /dev/null << 'EOF'
#!/bin/bash
cd /root/.openclaw/workspace
source .venv/bin/activate
python3 -m tg_sync.cli "$@"
EOF
sudo chmod +x /usr/local/bin/tg-sync

echo ""
echo "=== Installation Complete ==="
echo ""
echo "Usage:"
echo "  tg-sync setup    # Login to Telegram"
echo "  tg-sync sync     # Sync all channels (7 days)"
echo "  tg-sync web      # Start web UI"
echo ""