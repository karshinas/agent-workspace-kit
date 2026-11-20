#!/usr/bin/env bash
# agent-workspace-kit machine installer
set -e

KIT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN_DIR="${HOME}/.local/bin"

mkdir -p "$BIN_DIR"

echo "╔════════════════════════════════════════════════════════════════════╗"
echo "║             Installing Agent Workspace Kit                         ║"
echo "╚════════════════════════════════════════════════════════════════════╝"
echo ""

# 1. Symlink CLIs
echo "🔗 Linking CLIs into ~/.local/bin/ ..."
ln -sf "$KIT_DIR/scripts/bootstrap.py" "$BIN_DIR/agentkit"
ln -sf "$KIT_DIR/scripts/watch_worker.py" "$BIN_DIR/agentkit-watch"
ln -sf "$KIT_DIR/scripts/voice_wrap.py" "$BIN_DIR/voice-wrap"
ln -sf "$KIT_DIR/scripts/voice_prompt.py" "$BIN_DIR/voice-prompt"
chmod +x "$KIT_DIR/scripts/bootstrap.py" "$KIT_DIR/scripts/watch_worker.py" "$KIT_DIR/scripts/voice_wrap.py" "$KIT_DIR/scripts/voice_prompt.py"
echo "   ✔ agentkit -> $BIN_DIR/agentkit"
echo "   ✔ agentkit-watch -> $BIN_DIR/agentkit-watch"
echo "   ✔ voice-wrap -> $BIN_DIR/voice-wrap"
echo "   ✔ voice-prompt -> $BIN_DIR/voice-prompt"

# Check PATH
if [[ ":$PATH:" != *":$BIN_DIR:"* ]]; then
    echo ""
    echo "⚠️  WARNING: $BIN_DIR is not in your \$PATH."
    echo "   Add this line to your ~/.bashrc or ~/.zshrc:"
    echo "   export PATH=\"\$HOME/.local/bin:\$PATH\""
fi

# 2. Check system packages
echo ""
echo "📦 Checking system packages..."
if ! command -v arecord &>/dev/null; then
    echo "   ℹ️  'arecord' not found (needed for voice push-to-talk)."
    echo "      Install it via: sudo apt-get install -y alsa-utils"
else
    echo "   ✔ arecord (alsa-utils) detected"
fi

if ! command -v notify-send &>/dev/null; then
    echo "   ℹ️  'notify-send' not found (optional for desktop alerts)."
    echo "      Install it via: sudo apt-get install -y libnotify-bin"
else
    echo "   ✔ notify-send detected"
fi

# 3. Python dependencies
if [ -f "$KIT_DIR/requirements.txt" ]; then
    echo ""
    echo "🐍 Checking Python dependencies..."
    if command -v pip3 &>/dev/null; then
        pip3 install --user -q -r "$KIT_DIR/requirements.txt" || true
        echo "   ✔ Python dependencies checked/installed"
    elif command -v pip &>/dev/null; then
        pip install --user -q -r "$KIT_DIR/requirements.txt" || true
        echo "   ✔ Python dependencies checked/installed"
    else
        echo "   ℹ️  pip not found. Please install Python packages manually:"
        echo "      pip install -r $KIT_DIR/requirements.txt"
    fi
fi

# 4. Herdr Core templates registration
echo ""
echo "📋 Registering Herdr role templates..."
HERDR_TEMPLATES_DIR="${HOME}/.config/herdr-core/templates"
if [ -d "$KIT_DIR/core/templates" ]; then
    mkdir -p "$HERDR_TEMPLATES_DIR"
    cp -r "$KIT_DIR/core/templates/"* "$HERDR_TEMPLATES_DIR/"
    echo "   ✔ Templates installed into $HERDR_TEMPLATES_DIR"
fi

# 5. Run agentkit doctor
echo ""
python3 "$KIT_DIR/scripts/bootstrap.py" doctor || true

echo ""
echo "✨ Installation complete! You can now run:"
echo "   agentkit configure      # Setup engine/model failovers for your project"
echo "   agentkit doctor         # Inspect environment health"
echo "   voice-wrap agy          # Launch Antigravity with Push-to-Talk"
echo "   voice-wrap claude       # Launch Claude Code with Push-to-Talk"
echo "   voice-wrap codex        # Launch OpenAI Codex with Push-to-Talk"
