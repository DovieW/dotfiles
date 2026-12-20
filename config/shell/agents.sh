# shellcheck shell=bash
for dot_name in c oc cop ocr ocrl ocrf copr coprl coprf; do
  unalias "$dot_name" 2>/dev/null || :
done
unset dot_name
alias c='codex'
oc() { command opencode --auto "$@"; }
cop() { copilot --allow-all "$@"; }

dot_resume_agent() {
  local tool="$1" mode="$2" result folder sid query="" runner=python3
  shift 2
  case "$mode" in
    resume|find) if [ "$#" -gt 0 ]; then query=$1; shift; fi ;;
  esac
  case "$OSTYPE" in cygwin*|msys*|win32*) runner=python ;; esac
  result=$(PYTHONUTF8=1 "$runner" "$DOTFILES_ROOT/config/shell/agent-resume" "$tool" "$mode" "$query") || return
  [ -n "$result" ] || return 0
  result=${result//$'\r'/}
  sid=${result%%$'\n'*}
  folder=${result#*$'\n'}
  if [ "$runner" = python ]; then folder=$(cygpath -u "$folder") || return; fi
  builtin cd -- "$folder" || return
  case "$tool" in
    opencode) oc --session "$sid" "$@" ;;
    copilot) cop --resume="$sid" "$@" ;;
    codex) command codex resume "$sid" "$@" ;;
  esac
}
ocr() { dot_resume_agent opencode resume "$@"; }
ocrl() { dot_resume_agent opencode latest "$@"; }
ocrf() { dot_resume_agent opencode find "$@"; }
copr() { if [ "$#" -eq 0 ]; then cop --resume; else cop --resume="$1" "${@:2}"; fi; }
coprl() { dot_resume_agent copilot latest "$@"; }
coprf() { dot_resume_agent copilot find "$@"; }
case "$OSTYPE" in
  cygwin*|msys*|win32*)
    cr() { command codex resume "$@"; }
    crl() { dot_resume_agent codex latest "$@"; }
    crf() { dot_resume_agent codex find "$@"; }
    ;;
esac
