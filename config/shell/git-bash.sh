# shellcheck shell=bash
# Interactive Git for Windows setup. Keep the native prompt and completion.
[[ $- == *i* ]] || return 0

export DOTFILES_ROOT="${BASH_SOURCE[0]%/config/shell/git-bash.sh}"
unalias cat 2>/dev/null || :
# shellcheck disable=SC1091
. "$DOTFILES_ROOT/config/shell/common.sh"
# Let Windows gh use its normal credentials and configuration directory.
unset XDG_CONFIG_HOME

shopt -s autocd cdspell histappend
HISTCONTROL=erasedups:ignoreboth
HISTIGNORE='&:[ ]*:exit:ls:bg:fg:history:clear'
HISTSIZE=100000
HISTFILESIZE=100000
HISTTIMEFORMAT='%F %T '
bind 'set completion-ignore-case on'
bind 'set completion-map-case on'
bind '"\e[A": history-search-backward'
bind '"\e[B": history-search-forward'
bind '"\C-p": history-search-backward'
bind '"\C-n": history-search-forward'

# Copy raw bytes to Windows without the interactive cat wrapper or a pager.
cclip() ( set -o pipefail; command cat -- "$@" | clip.exe; )
cl() { builtin cd "$@" >/dev/null && l; }
vg() { groot && v "$@"; }
alias c....='cd ../../../..'
alias c.....='cd ../../../../..'
alias gswitcher="git switcher"
alias bashrc='v "$HOME/.bashrc"'
alias bashrcs='source "$HOME/.bashrc"'
alias mgrep='grep --color=auto --ignore-case --line-number --initial-tab'
alias mrg='rg --color=auto --ignore-case --column --heading --hidden --line-number --search-zip --sort=path --stats --trim --with-filename'
alias clear='clear -x'
alias less='less -R'
if [[ ${BASH_ALIASES[ls]-} == eza ]]; then
  alias lll='ll --header --created --group --accessed --blocksize --links --inode'
  alias llll='lll --total-size'
  alias lt='ll --reverse --sort=time'
  alias lf='ll --only-files'
  alias ld='ll --only-dirs'
  alias lr='ll --recurse'
fi

# Start the picker only on demand. NUL delimiters preserve spaces in file names.
search() {
  local selected
  IFS= read -r -d '' selected < <(fd --hidden --print0 | fzf --read0 --print0 --query="${1-}") || return
  if [[ -d $selected ]]; then
    builtin cd -- "$selected"
  else
    v "$selected"
  fi
}
vfd() {
  local selected
  IFS= read -r -d '' selected < <(fd --type f --fixed-strings --print0 -- "${1-}" | fzf --read0 --print0 --select-1 --exit-0) || return
  v "$selected"
}
vgfd() { groot && vfd "$@"; }
