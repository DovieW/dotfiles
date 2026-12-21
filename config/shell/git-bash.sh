# shellcheck shell=bash
# Git for Windows owns the prompt, completion and keybindings.
[[ $- == *i* ]] || return 0
export DOTFILES_ROOT="${BASH_SOURCE[0]%/config/shell/git-bash.sh}"
export REPOS="${REPOS:-$HOME/repos}"
# Keep Rex on the same state directory as its sign-in launcher.
export XDG_STATE_HOME="${XDG_STATE_HOME:-$HOME/.local/state}"
# shellcheck disable=SC1091
. "$DOTFILES_ROOT/config/shell/agents.sh"

alias g=git
alias repos='cd "$REPOS"'
alias c-='cd -'
alias c.='cd ..'
alias c..='cd ../..'
alias c...='cd ../../..'
alias c....='cd ../../../..'
alias c.....='cd ../../../../..'
alias l='ls -1AF'
alias ll='ls -hlAF'
alias lt='ls -hlAFtr'
alias v=vim
alias bashrc='v "$HOME/.bashrc"'
alias bashrcs='source "$HOME/.bashrc"'
alias mgrep='grep --color=auto --ignore-case --line-number --initial-tab'
alias mrg='rg --color=auto --ignore-case --column --heading --hidden --line-number'
alias gswitcher='git switcher'

cclip() ( set -o pipefail; command cat -- "$@" | clip.exe; )

# Accept a quoted Windows directory in Git Bash and Cygwin.
if command -v cygpath >/dev/null 2>&1; then
  cdcyg() {
    local directory
    directory=$(cygpath -u "$@") || return
    cd -- "$directory" || return
  }
  if [ -n "${BASH_VERSION-}" ]; then
    export -f cdcyg
  fi
fi
