# shellcheck shell=bash
# Shared interactive shell settings. Keep this file valid in both Bash and Zsh.

export REPOS="${REPOS:-$HOME/repos}"
export XDG_CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
export XDG_CACHE_HOME="${XDG_CACHE_HOME:-$HOME/.cache}"
export XDG_STATE_HOME="${XDG_STATE_HOME:-$HOME/.local/state}"
# Keep Graphviz available to programs. Only interactive shells get the alias.
case $- in
  *i*) alias dot=dotfiles ;;
esac
if [ -f "$XDG_CONFIG_HOME/shell/local.env" ] && [ -r "$XDG_CONFIG_HOME/shell/local.env" ]; then
  # shellcheck disable=SC1091
  . "$XDG_CONFIG_HOME/shell/local.env"
fi
export VP_HOME="${VP_HOME:-$HOME/.vite-plus}"
export CLICOLOR=1
unset NO_COLOR

dot_fzf_config="${XDG_CONFIG_HOME}/fzf/fzfrc"
if [ -r "$dot_fzf_config" ]; then
  export FZF_DEFAULT_OPTS_FILE="$dot_fzf_config"
elif [ -n "${DOTFILES_ROOT:-}" ] && [ -r "$DOTFILES_ROOT/config/fzf/fzfrc" ]; then
  export FZF_DEFAULT_OPTS_FILE="$DOTFILES_ROOT/config/fzf/fzfrc"
fi
unset dot_fzf_config

# The common file owns appearance; each picker owns its geometry and preview.
export FZF_CTRL_T_OPTS="--height=75% --layout=reverse --input-label=' Files ' --list-label=' Results ' --preview-label=' Preview ' --prompt='Find › ' --preview='dot-fzf-preview {}' --preview-window='right,50%,border-left,<50(down,45%,border-top)' --bind='ctrl-/:toggle-preview'"
export FZF_ALT_C_OPTS="--height=65% --layout=reverse --input-label=' Directories ' --list-label=' Results ' --preview-label=' Preview ' --prompt='Go › ' --preview='dot-fzf-preview {}' --preview-window='right,50%,border-left,<50(down,45%,border-top)' --bind='ctrl-/:toggle-preview'"
export FZF_CTRL_R_OPTS="--height=60% --layout=reverse --input-label=' History ' --list-label=' Entries ' --prompt='Recall › '"

dot_path_prepend() {
  [ -n "${1:-}" ] || return 0
  case ":$PATH:" in
    *":$1:"*) ;;
    *) PATH="$1${PATH:+:$PATH}" ;;
  esac
}

dot_path_prepend "$HOME/.local/bin"
dot_path_prepend "$HOME/bin"
dot_path_prepend "$HOME/.cargo/bin"
dot_path_prepend "$HOME/go/bin"
dot_path_prepend "$HOME/.bun/bin"
dot_path_prepend "$VP_HOME/bin"
dot_path_prepend "/home/linuxbrew/.linuxbrew/bin"
if [ -x "$HOME/.local/bin/herdr" ] && [ "$HOME/.local/bin/herdr" -ef "${DOTFILES_ROOT:-$HOME/repos/dotfiles}/config/herdr/launcher" ]; then
  case "$PATH" in
    "$HOME/.local/bin"|"$HOME/.local/bin:"*) ;;
    *) PATH="$HOME/.local/bin:$PATH" ;;
  esac
fi
export PATH

# Codex and other automation deliberately set GIT_PAGER=cat so commands cannot
# block on an interactive pager. A long-lived tmux server can accidentally pass
# that override into later user shells, where it would take precedence over the
# managed Delta configuration. Keep the automation behavior non-interactively,
# but restore normal Git paging for people at a prompt.
case $- in
  *i*) unset GIT_PAGER ;;
esac

if command -v nvim >/dev/null 2>&1; then
  export EDITOR=nvim VISUAL=nvim FCEDIT=nvim
elif command -v vim >/dev/null 2>&1; then
  export EDITOR=vim VISUAL=vim FCEDIT=vim
else
  export EDITOR=nano VISUAL=nano FCEDIT=nano
fi

for dot_bw_socket in \
  "$HOME/.bitwarden-ssh-agent.sock" \
  "$HOME/snap/bitwarden/current/.bitwarden-ssh-agent.sock"
do
  if [ -S "$dot_bw_socket" ]; then
    export SSH_AUTH_SOCK="$dot_bw_socket"
    break
  fi
done
unset dot_bw_socket

alias g='git'
alias c='codex'
unalias cr 2>/dev/null || :
unalias crl 2>/dev/null || :
cr() {
  local uuid_pattern='^[[:xdigit:]]{8}-[[:xdigit:]]{4}-[[:xdigit:]]{4}-[[:xdigit:]]{4}-[[:xdigit:]]{12}$'
  if [[ "${1:-}" =~ $uuid_pattern ]]; then
    "${DOTFILES_ROOT:-$HOME/repos/dotfiles}/scripts/herdr-workspace" resume "$@"
  else
    command codex resume "$@"
  fi
}
crl() {
  local picker thread_id
  case "${1:-}" in
    -h|--help) command codex resume --help; return ;;
  esac
  picker="${DOTFILES_ROOT:-$HOME/repos/dotfiles}/config/shell/codex-resume-fzf"
  thread_id=$("$picker" --latest-in-cwd) || return
  "${DOTFILES_ROOT:-$HOME/repos/dotfiles}/scripts/herdr-workspace" resume --current-directory "$thread_id" "$@"
}
unalias crfzf 2>/dev/null || :
unset -f crfzf 2>/dev/null || :
crf() {
  local picker selection thread_id archived folder
  picker="${DOTFILES_ROOT:-$HOME/repos/dotfiles}/config/shell/codex-resume-fzf"
  case "${1:-}" in
    -h|--help) "$picker" --help; return ;;
  esac
  selection=$("$picker" --shell-selection "$@") || return
  [ -n "$selection" ] || return 0
  IFS=' ' read -r thread_id archived <<< "${selection%%$'\n'*}"
  # The trailing marker preserves directories ending in a newline.
  folder=${selection#*$'\n'}
  builtin cd -- "${folder%.}" || return
  if [ "$archived" = 1 ]; then
    "${DOTFILES_ROOT:-$HOME/repos/dotfiles}/scripts/herdr-workspace" resume --current-directory --archived "$thread_id"
  else
    "${DOTFILES_ROOT:-$HOME/repos/dotfiles}/scripts/herdr-workspace" resume --current-directory "$thread_id"
  fi
}
# shellcheck disable=SC1091
[ ! -r "${DOTFILES_ROOT:-$HOME/repos/dotfiles}/config/shell/agents.sh" ] || . "${DOTFILES_ROOT:-$HOME/repos/dotfiles}/config/shell/agents.sh"

alias t='tmux'
alias tls='tmux ls'
alias ta='tmux attach'
alias tm='tmux'
alias tmls='tmux ls'
alias tma='tmux attach'
alias repos='cd "$REPOS"'
alias c-='cd -'
alias c.='cd ..'
alias c..='cd ../..'
alias c...='cd ../../..'

if command -v eza >/dev/null 2>&1; then
  alias ls='eza'
  alias l='eza --oneline --classify --color=auto --icons=auto --all --group-directories-first'
  alias ll='eza --long --all --group-directories-first --git --icons=auto'
else
  alias l='ls -1AF --color=auto'
  alias ll='ls -hlAF --color=auto'
fi

cat() {
  if [ "$#" -eq 1 ] && [ -f "$1" ]; then
    case "$1" in
      *.md)
        if command -v glow >/dev/null 2>&1; then
          command glow -- "$1"
          return
        fi
        ;;
    esac
  fi

  if command -v bat >/dev/null 2>&1; then
    command bat --no-paging --plain "$@"
  else
    command cat "$@"
  fi
}

groot() {
  local root
  root="$(git rev-parse --show-toplevel 2>/dev/null)" || return
  cd "$root" || return
}

v() {
  "${V_EDITOR:-$EDITOR}" "$@"
}

mkcd() {
  mkdir -p -- "$1" && cd -- "$1" || return
}

# Keep the command available immediately through the managed shell configuration.
ytm() {
  "${DOTFILES_ROOT:-$HOME/repos/dotfiles}/config/shell/ytm" "$@"
}

dot_ssh_select() {
  if [ "$#" -gt 0 ]; then
    command ssh "$@"
    return
  fi
  if ! command -v fzf >/dev/null 2>&1; then
    echo "fzf is required for interactive SSH host selection." >&2
    return 1
  fi
  local host
  host="$(
    awk '/^Host / {for (i=2;i<=NF;i++) if ($i !~ /[*?!]/) print $i}' "$HOME/.ssh/config" 2>/dev/null \
      | fzf --height=55% --layout=reverse \
          --input-label=' SSH hosts ' --list-label=' Hosts ' --prompt='Connect › '
  )"
  [ -n "$host" ] && command ssh "$host"
}

# Only the first interactive shell started by this Herdr server can claim a picker.
# Run it directly before reading commands. Never type into an existing terminal.
dot_herdr_startup_picker() {
  local marker saved_cwd
  [[ -n ${HERDR_PANE_ID:-} && ${SYSTEMD_EXEC_PID:-} == "$PPID" &&
     -n ${XDG_RUNTIME_DIR:-} && ${RUNTIME_DIRECTORY:-} == "$XDG_RUNTIME_DIR/dot-herdr-pickers" &&
     ${HERDR_PANE_ID} != */* && -t 0 && -t 1 ]] || return 0
  marker="$RUNTIME_DIRECTORY/$HERDR_PANE_ID"
  [[ -f "$marker" ]] || return 0
  IFS= read -r saved_cwd < "$marker" || return 0
  command unlink "$marker" || return 0
  [[ "$saved_cwd" == "$PWD" ]] || return 0
  crf --cwd
}
