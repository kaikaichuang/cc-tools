# cci: Alt+I replaces the typed request with a shell command from Claude (see ask.py).
# Loaded from ~/.zshrc by install.sh.
_cci_ask=${0:A:h}/ask.py

_cci() {
  [[ -z $BUFFER ]] && return
  local query=$BUFFER screen=""
  zle -R "asking claude..."
  [[ -n $TMUX ]] && screen=$(tmux capture-pane -p -J 2>/dev/null)
  local answer=$(python3 "$_cci_ask" "$query" "$(fc -ln -1)" "$screen" 2>/dev/null)
  if [[ $answer == "# "* || -z $answer ]]; then
    zle -M "${answer:-# no answer (is python3 3.7+ and claude on PATH?)}"
  else
    BUFFER=$answer
    CURSOR=$#BUFFER
  fi
}
zle -N _cci
bindkey '^[i' _cci
