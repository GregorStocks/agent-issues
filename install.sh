#!/bin/bash
# Install agent-issues skills and CLI commands.
#
# Usage:
#   ./install.sh
#
# This installs the Python CLI with `uv tool install --editable`, then links
# the skills into Claude Code, Codex, and Antigravity skill directories.

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
SKILLS_DIR="$SCRIPT_DIR/skills"

if ! command -v uv >/dev/null 2>&1; then
    echo "Error: uv is required to install agent-issues." >&2
    exit 1
fi

uv tool install --force --editable "$SCRIPT_DIR"
UV_BIN_DIR="$(uv tool dir --bin)"

link_skills() {
    local dest_dir="$1"
    mkdir -p "$dest_dir"

    for skill_dir in "$SKILLS_DIR"/*/; do
        local skill_name
        local target
        skill_name="$(basename "$skill_dir")"
        target="$dest_dir/$skill_name"
        if [ -L "$target" ]; then
            rm "$target"
        elif [ -e "$target" ]; then
            echo "Warning: $target exists and is not a symlink, skipping"
            continue
        fi
        ln -s "$skill_dir" "$target"
        echo "Linked: $target -> $skill_dir"
    done
}

# Claude Code global skills
link_skills "$HOME/.claude/skills"

# Codex global skills
CODEX_HOME_DIR="${CODEX_HOME:-$HOME/.codex}"
link_skills "$CODEX_HOME_DIR/skills"

# Antigravity global skills
link_skills "$HOME/.gemini/config/skills"

echo ""
echo "Skills installed."
echo ""
echo "CLI tools installed via uv."
echo "Tool bin dir: $UV_BIN_DIR"
echo ""
echo "If the commands are not on your PATH yet, run:"
echo ""
echo "  uv tool update-shell"
echo ""
echo "To get the shell wrappers plus cod/cld aliases in zsh, add this to ~/.zshrc:"
echo ""
echo "  source $SCRIPT_DIR/agent-issues-zshrc.sh"
