# rcfile for recorded terminal takes (ttyd -> bash --rcfile). No secrets here.
cd "${FP_REPO:?}" || exit 1
export PS1='\[\e[38;5;141m\]falcons\[\e[0m\] \[\e[38;5;245m\]$\[\e[0m\] '
export COLUMNS LINES
export UV_NO_PROGRESS=1 NO_COLOR= FORCE_COLOR=1
# `fp` as typed on screen = the real CLI, with env keys redacted from its output.
fp() { uv run --quiet fp "$@" 2>&1 | video/tapes/redact.sh; return "${PIPESTATUS[0]}"; }
# helper for hidden setup lines: latest plan id in a given state
latest_plan() { uv run --quiet fp ledger 2>/dev/null | awk -v s="$1" '$3==s {print $2; exit}'; }
bind 'set enable-bracketed-paste off' 2>/dev/null
clear
