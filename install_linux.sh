#!/usr/bin/env bash
# PROSPA Linux Install & Auto-Start Setup
# Run with: bash install_linux.sh

set -e

PROSPA_DIR="$(cd "$(dirname "$0")" && pwd)"
SERVICE_FILE="$PROSPA_DIR/prospa.service"
SYSTEMD_DIR="/etc/systemd/system"
VENV_DIR="$PROSPA_DIR/venv"
CURRENT_USER="$(whoami)"

echo "========================================"
echo "  PROSPA Linux Install Script"
echo "========================================"
echo ""
echo "Install path : $PROSPA_DIR"
echo "Current user : $CURRENT_USER"
echo ""

# ── 1. Python virtual environment ─────────────────────────────────────────
if [ ! -d "$VENV_DIR" ]; then
    echo "[1/5] Creating Python virtual environment..."
    python3 -m venv "$VENV_DIR"
else
    echo "[1/5] Virtual environment already exists."
fi

echo "[2/5] Installing Python dependencies..."
"$VENV_DIR/bin/pip" install --upgrade pip -q
"$VENV_DIR/bin/pip" install -r "$PROSPA_DIR/requirements.txt" -q
echo "      Dependencies installed."

# ── 2. Ollama check ────────────────────────────────────────────────────────
echo "[3/5] Checking Ollama..."
if command -v ollama &>/dev/null; then
    echo "      Ollama found: $(ollama --version)"
    echo "      Pulling llama3 model (this may take a while)..."
    ollama pull llama3 || echo "      Could not pull model — run 'ollama pull llama3' manually."
else
    echo "      Ollama NOT found. Install from: https://ollama.ai"
    echo "      Then run: ollama pull llama3"
fi

# ── 3. Systemd service ────────────────────────────────────────────────────
echo "[4/5] Installing systemd service..."

# Patch the service file with correct paths and user
sed \
    -e "s|/opt/prospa|$PROSPA_DIR|g" \
    -e "s|%i|$CURRENT_USER|g" \
    "$SERVICE_FILE" \
    | sudo tee "$SYSTEMD_DIR/prospa.service" > /dev/null

sudo systemctl daemon-reload
sudo systemctl enable prospa.service
echo "      systemd service installed and enabled."

# ── 4. Microphone permissions ─────────────────────────────────────────────
echo "[5/5] Ensuring audio group membership..."
sudo usermod -aG audio "$CURRENT_USER" 2>/dev/null || true

# ── Done ──────────────────────────────────────────────────────────────────
echo ""
echo "========================================"
echo "  Installation Complete!"
echo "========================================"
echo ""
echo "Commands:"
echo "  Start now   : sudo systemctl start prospa"
echo "  Stop        : sudo systemctl stop prospa"
echo "  View logs   : journalctl -u prospa -f"
echo "  Run manually: $VENV_DIR/bin/python $PROSPA_DIR/main.py"
echo "  Text mode   : $VENV_DIR/bin/python $PROSPA_DIR/main.py --text"
echo ""
echo "PROSPA will auto-start on next boot."
