#!/bin/sh
# Install cc-tools without sudo. Choose the tools:  install.sh [ccs] [cci] [ccline]
#   ccs     Claude Code session menu and archive: links bin/ into ~/.local/bin
#   cci     Alt+I in zsh asks Claude for a command: one `source` line in ~/.zshrc
#   ccline  status line with context use and cache countdown: statusLine in ~/.claude/settings.json
# With no arguments it asks about each tool (from a script it installs ccs only, as before).
# Run again any time; `git pull` updates the tools in place.
set -e
repo=$(cd "$(dirname "$0")" && pwd)
bin="$HOME/.local/bin"

ask() {
    printf '%s [Y/n] ' "$1"
    read -r a
    case $a in [nN]*) return 1 ;; esac
}

if [ $# -gt 0 ]; then
    tools="$*"
elif [ -t 0 ]; then
    tools=""
    ask "Install ccs (Claude Code session menu and archive)?" && tools="ccs"
    ask "Install cci (Alt+I in zsh asks Claude for a shell command)?" && tools="$tools cci"
    ask "Install ccline (status line: context use and prompt-cache countdown)?" && tools="$tools ccline"
else
    tools="ccs"
fi
for tool in $tools; do
    case $tool in ccs|cci|ccline) ;; *) echo "unknown tool: $tool (choose from ccs, cci, ccline)"; exit 1 ;; esac
done

install_ccs() {
    mkdir -p "$bin"
    for tool in "$repo"/bin/*; do
        name=$(basename "$tool")
        if [ -e "$bin/$name" ] && [ ! -L "$bin/$name" ]; then
            mv "$bin/$name" "$bin/$name.bak"
            echo "kept your old $bin/$name as $name.bak"
        fi
        ln -sfn "$tool" "$bin/$name"
        echo "linked $bin/$name -> $tool"
    done

    # Archived sessions from older versions (cc-archive) move to the current place.
    new="${CCS_DIR:-$HOME/.local/share/ccs}"
    for old in "$HOME/.claude/session-archive" "$HOME/.local/share/cc-archive"; do
        [ -d "$old" ] || continue
        mkdir -p "$new"
        for d in "$old"/* "$old"/.pending "$old"/.keep; do
            [ -d "$d" ] || continue
            mkdir -p "$new/$(basename "$d")"
            mv -n "$d"/* "$new/$(basename "$d")/" 2>/dev/null || true
            rmdir "$d" 2>/dev/null || true
        done
        rmdir "$old" 2>/dev/null && echo "moved old archive $old -> $new" || echo "check $old: some files were not moved"
    done

    case ":$PATH:" in
        *":$bin:"*) ;;
        *) echo "add to your ~/.zshrc or ~/.bashrc:  export PATH=\"\$HOME/.local/bin:\$PATH\"" ;;
    esac
}

install_cci() {
    zshrc="${ZDOTDIR:-$HOME}/.zshrc"
    if grep -qF "$repo/cci/cci.zsh" "$zshrc" 2>/dev/null; then
        echo "cci is already loaded in $zshrc"
    else
        printf '\nsource "%s"  # cci: Alt+I asks Claude for a command\n' "$repo/cci/cci.zsh" >> "$zshrc"
        echo "added a line to $zshrc that loads cci; open a new zsh, type a request, press Alt+I"
    fi
    command -v zsh >/dev/null || echo "warning: zsh not found; cci works only in zsh"
    command -v claude >/dev/null || echo "warning: claude not found on PATH; cci needs Claude Code"
}

install_ccline() {
    python3 - "$repo/statusline/ccline.py" <<'EOF'
import json, shutil, sys
from pathlib import Path
f = Path.home() / ".claude" / "settings.json"
settings = json.loads(f.read_text()) if f.is_file() else {}
new = {"type": "command", "command": f'python3 "{sys.argv[1]}"', "refreshInterval": 5}
old = settings.get("statusLine")
if old == new:
    print("ccline is already your status line")
    sys.exit(0)
if old:
    shutil.copy(f, f.with_name("settings.json.bak-ccline"))
    print(f"replaced your status line ({old.get('command')}); the old settings are in {f}.bak-ccline")
settings["statusLine"] = new
f.parent.mkdir(parents=True, exist_ok=True)
f.write_text(json.dumps(settings, indent=2, ensure_ascii=False) + "\n")
print(f"set the status line in {f}; it shows from the next claude start")
EOF
}

for tool in $tools; do "install_$tool"; done
python3 -c 'import sys; sys.exit(sys.version_info < (3, 7))' 2>/dev/null \
    || echo "warning: cc-tools needs python3 3.7 or newer on PATH"
