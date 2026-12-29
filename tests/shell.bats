#!/usr/bin/env bats

@test "mbash runs non-interactively without the full bashrc" {
  run env DOTFILES_ROOT="$BATS_TEST_DIRNAME/.." \
    "$BATS_TEST_DIRNAME/../config/shell/mbash" -lc 'printf "%s" "$REPOS"'
  [ "$status" -eq 0 ]
  [ "$output" = "$HOME/repos" ]
}

@test "mbash prompt is visibly labeled without dynamic work" {
  run env DOTFILES_ROOT="$BATS_TEST_DIRNAME/.." \
    bash --noprofile --rcfile "$BATS_TEST_DIRNAME/../config/shell/minimal-bashrc" \
    -ic 'printf "%s" "$PS1"'
  [ "$status" -eq 0 ]
  [[ "$output" == *"[mbash]"* ]]
  run grep -E 'command -v|git |\$\(' "$BATS_TEST_DIRNAME/../config/shell/minimal-bashrc"
  [ "$status" -eq 1 ]
}

@test "full Bash prompt shows mode path Git context and exit status" {
  run env DOTFILES_ROOT="$BATS_TEST_DIRNAME/.." \
    bash --noprofile --rcfile "$BATS_TEST_DIRNAME/../config/shell/bashrc" \
    -ic '__dot_bash_prompt 7; printf "%s" "$PS1"'
  [ "$status" -eq 0 ]
  [[ "$output" == *"bash"* ]]
  [[ "$output" == *'\w'* ]]
  [[ "$output" == *"git:"* ]]
  [[ "$output" == *"[7]"* ]]
  [[ "$output" == *"❯"* ]]
}

@test "shell startup files do not persist a Bitwarden session" {
  run grep -R -E 'export[[:space:]]+BW_SESSION|BW_SESSION=' "$BATS_TEST_DIRNAME/../config/shell"
  [ "$status" -eq 1 ]
}

@test "interactive shells discard automation Git pager overrides" {
  run env GIT_PAGER=cat bash --noprofile --norc -ic \
    'source "$1"; printf "RESULT=%s" "${GIT_PAGER-unset}"' bash \
    "$BATS_TEST_DIRNAME/../config/shell/common.sh"
  [ "$status" -eq 0 ]
  [[ "$output" == *"RESULT=unset" ]]

  run env GIT_PAGER=cat bash --noprofile --norc -c \
    'source "$1"; printf "%s" "$GIT_PAGER"' bash \
    "$BATS_TEST_DIRNAME/../config/shell/common.sh"
  [ "$status" -eq 0 ]
  [ "$output" = "cat" ]
}

@test "Git and tmux keep Delta available to interactive users" {
  run grep -F $'\tdiff = delta' "$BATS_TEST_DIRNAME/../config/git/delta.gitconfig"
  [ "$status" -eq 0 ]
  run grep -F 'set-environment -gu GIT_PAGER' "$BATS_TEST_DIRNAME/../config/tmux/tmux.conf"
  [ "$status" -eq 0 ]
}

@test "terminal aliases remain owned by tmux" {
  run bash --noprofile --norc -c \
    'source "$1"; alias t; alias tls; alias ta' bash \
    "$BATS_TEST_DIRNAME/../config/shell/common.sh"
  [ "$status" -eq 0 ]
  [[ "$output" == *"alias t='tmux'"* ]]
  [[ "$output" == *"alias tls='tmux ls'"* ]]
  [[ "$output" == *"alias ta='tmux attach'"* ]]

  run grep -F "alias t='herdr'" "$BATS_TEST_DIRNAME/../config/shell/common.sh"
  [ "$status" -eq 1 ]
}

@test "cat renders one Markdown file with Glow and preserves Bat otherwise" {
  fake_bin="$BATS_TEST_TMPDIR/cat-bin"
  call_log="$BATS_TEST_TMPDIR/cat-calls"
  markdown="$BATS_TEST_TMPDIR/notes.md"
  text_file="$BATS_TEST_TMPDIR/notes.txt"
  mkdir -p "$fake_bin"
  printf '# heading\n' >"$markdown"
  printf 'plain text\n' >"$text_file"
  printf '%s\n' \
    '#!/bin/sh' \
    'printf "glow\\n" >>"$DOT_TEST_CAT_LOG"' \
    'printf "arg=%s\\n" "$@" >>"$DOT_TEST_CAT_LOG"' >"$fake_bin/glow"
  printf '%s\n' \
    '#!/bin/sh' \
    'printf "bat\\n" >>"$DOT_TEST_CAT_LOG"' \
    'printf "arg=%s\\n" "$@" >>"$DOT_TEST_CAT_LOG"' >"$fake_bin/bat"
  chmod +x "$fake_bin/glow" "$fake_bin/bat"

  run env PATH="$fake_bin:/usr/bin:/bin" DOT_TEST_CAT_LOG="$call_log" \
    bash --noprofile --norc -c \
    'source "$1"; PATH="$4:/usr/bin:/bin"; cat "$2"; cat "$3"; cat "$2" "$3"' bash \
    "$BATS_TEST_DIRNAME/../config/shell/common.sh" "$markdown" "$text_file" "$fake_bin"
  [ "$status" -eq 0 ]
  [ "$(grep -c '^glow$' "$call_log")" -eq 1 ]
  [ "$(grep -c '^bat$' "$call_log")" -eq 2 ]
  grep -Fxq "arg=--" "$call_log"
  grep -Fxq "arg=$markdown" "$call_log"
  grep -Fxq "arg=--no-paging" "$call_log"
  grep -Fxq "arg=--plain" "$call_log"
  grep -Fxq "arg=$text_file" "$call_log"
}

@test "shared fzf configuration contains presentation options only" {
  config="$BATS_TEST_DIRNAME/../config/fzf/fzfrc"
  run grep -E -- '--(height|preview|prompt|delimiter|multi)(=|$)' "$config"
  [ "$status" -eq 1 ]
  run grep -F -- '--style=full:rounded' "$config"
  [ "$status" -eq 0 ]
  run grep -F -- '--color=fg:#c9d1d9,bg:#07090d' "$config"
  [ "$status" -eq 0 ]
}

@test "fzf preview renders files and directories without executing them" {
  preview="$BATS_TEST_DIRNAME/../config/fzf/preview"
  sample="$BATS_TEST_TMPDIR/fzf-preview"
  marker="$BATS_TEST_TMPDIR/should-not-exist"
  mkdir -p "$sample/directory"
  printf '#!/bin/sh\ntouch "%s"\n' "$marker" >"$sample/example.sh"
  chmod +x "$sample/example.sh"
  printf 'inside\n' >"$sample/directory/child.txt"

  run env PATH="/usr/bin:/bin" "$preview" "$sample/example.sh"
  [ "$status" -eq 0 ]
  [[ "$output" == *'touch '* ]]
  [ ! -e "$marker" ]

  run env PATH="/usr/bin:/bin" "$preview" "$sample/directory"
  [ "$status" -eq 0 ]
  [[ "$output" == *'child.txt'* ]]
}

@test "clip selects the native Wayland clipboard backend" {
  fake_bin="$BATS_TEST_TMPDIR/clip-bin"
  clipboard="$BATS_TEST_TMPDIR/clipboard"
  mkdir -p "$fake_bin"
  printf '%s\n' \
    '#!/bin/sh' \
    'cat >"$DOT_TEST_CLIPBOARD"' >"$fake_bin/wl-copy"
  chmod +x "$fake_bin/wl-copy"

  run env -u WSL_INTEROP -u WSL_DISTRO_NAME PATH="$fake_bin:$PATH" WAYLAND_DISPLAY=wayland-0 \
    DOT_TEST_CLIPBOARD="$clipboard" \
    bash -c 'printf %s clipboard-text | "$1"' bash \
    "$BATS_TEST_DIRNAME/../config/shell/clip"
  [ "$status" -eq 0 ]
  [ "$(cat "$clipboard")" = "clipboard-text" ]
}

@test "cclip concatenates files through clip" {
  fake_bin="$BATS_TEST_TMPDIR/cclip-bin"
  clipboard="$BATS_TEST_TMPDIR/cclip-output"
  first="$BATS_TEST_TMPDIR/first"
  second="$BATS_TEST_TMPDIR/second"
  mkdir -p "$fake_bin"
  printf '#!/bin/sh\ncat >\"$DOT_TEST_CLIPBOARD\"\n' >"$fake_bin/clip"
  chmod +x "$fake_bin/clip"
  printf first >"$first"
  printf second >"$second"

  run env PATH="$fake_bin:$PATH" CLIP_COMMAND="$fake_bin/clip" \
    DOT_TEST_CLIPBOARD="$clipboard" \
    "$BATS_TEST_DIRNAME/../config/shell/cclip" "$first" "$second"
  [ "$status" -eq 0 ]
  [ "$(cat "$clipboard")" = "firstsecond" ]
}

@test "dot-rdp always hands personal files and Work downloads to Reminenow" {
  bats_require_minimum_version 1.5.0
  export HOME="$BATS_TEST_TMPDIR/home"
  mkdir -p "$HOME/.local/bin"
  export PATH="$HOME/.local/bin:$PATH"
  printf '#!/bin/sh\nexit 9\n' >"$HOME/.local/bin/remmina"
  printf '#!/bin/sh\necho "$1"\necho "$2"\n' >"$HOME/.local/bin/reminenow"
  chmod +x "$HOME"/.local/bin/*
  launcher="$BATS_TEST_DIRNAME/../config/rdp/dot-rdp"
  for name in 'My PC.rdp' personal.RDP azure.rdpw profile.remmina Work.rdp; do
    file="$BATS_TEST_TMPDIR/$name"
    echo 'full address:s:example.invalid' >"$file"
    if [[ $name == Work.rdp ]]; then echo 'gatewayaccesstoken:s:fixture' >>"$file"; fi
    run "$launcher" "$file"
    [ "$status" -eq 0 ]
    [ "${lines[0]}" = --connect ]
    [ "${lines[1]}" = "$file" ]
    [ -f "$file" ]
  done
  run -127 env DOT_REMINENOW_CLIENT="$HOME/missing" "$launcher" "$file"
  [ "$status" -eq 127 ]
}

@test "Reminenow setup checks without changes and keeps an existing installation" {
  export HOME="$BATS_TEST_TMPDIR/home"
  export XDG_CONFIG_HOME="$HOME/config" XDG_DATA_HOME="$HOME/data"
  setup_client="$BATS_TEST_DIRNAME/../scripts/install-reminenow"
  run "$setup_client" --check
  [ "$status" -ne 0 ]
  [ ! -e "$HOME" ]
  mkdir -p "$HOME/.local/bin" "$XDG_DATA_HOME/applications"
  touch "$XDG_DATA_HOME/applications/io.github.doview.Reminenow.desktop"
  cat >"$HOME/.local/bin/reminenow" <<'CLIENT'
#!/bin/sh
[ "$1" = --doctor ] || exit 1
echo '{"engine":true,"dependencies":true,"rdpewa":true,"rdp_plugin":true,"secret_plugin":true,"f5_helper":true,"running":[{"reopen_after_disconnect":true}],"audit_incomplete":false}'
CLIENT
  chmod +x "$HOME/.local/bin/reminenow"
  run "$setup_client" --ensure
  [ "$status" -eq 0 ]
  [[ "$output" == *"Reopen Reminenow"* ]]
  [ -f "$XDG_CONFIG_HOME/dotfiles/reminenow-default" ]
  [ ! -e "$XDG_CONFIG_HOME/remmina" ]
  run "$setup_client" --check
  [ "$status" -eq 0 ]
  run "$setup_client" --ensure
  [ "$status" -eq 0 ]
  [[ "$output" != *"CHANGED"* ]]

  seed="$XDG_CONFIG_HOME/dotfiles/reminenow-logon.notice"
  notice="$XDG_CONFIG_HOME/reminenow/logon.notice"
  [ ! -e "$notice" ]
  printf short >"$seed"
  chmod 600 "$seed"
  run "$setup_client" --ensure
  [ "$status" -ne 0 ]
  [ ! -e "$notice" ]
  truncate -s 26624 "$seed"
  run "$setup_client" --check
  [ "$status" -ne 0 ]
  [ ! -e "$notice" ]
  "$setup_client" --ensure
  cmp "$seed" "$notice"
  [ "$(stat -c %a "$notice")" = 600 ]
  "$setup_client" --check
  printf local >"$notice"
  run "$setup_client" --ensure
  [ "$status" -eq 0 ]
  [[ "$output" != *"CHANGED"* ]]
  [ "$(cat "$notice")" = local ]
}

@test "dot-remmina-f5 builds a private native-resolution fullscreen profile" {
  fake_bin="$BATS_TEST_TMPDIR/remmina-bin"
  fake_configure="$BATS_TEST_TMPDIR/configure-remmina"
  captured_profile="$BATS_TEST_TMPDIR/remmina-profile"
  captured_client="$BATS_TEST_TMPDIR/remmina-client"
  config_home="$BATS_TEST_TMPDIR/config"
  freerdp_lib="$config_home/dotfiles/remmina-freerdp"
  runtime_dir="$BATS_TEST_TMPDIR/runtime"
  rdp_file="$BATS_TEST_TMPDIR/f5-launch.rdp"
  mkdir -p "$fake_bin" "$runtime_dir" "$freerdp_lib"
  touch "$freerdp_lib/libfreerdp-client3.so.3"
  printf '%s\n' \
    '#!/usr/bin/env bash' \
    'printf "%s\n" "$3" "$LD_LIBRARY_PATH" >"$DOT_TEST_REMMINA_CLIENT"' \
    'cp "$2" "$DOT_TEST_REMMINA_PROFILE"' >"$fake_bin/remmina"
  chmod +x "$fake_bin/remmina"
  printf '#!/bin/sh\nexit 0\n' >"$fake_configure"
  chmod +x "$fake_configure"
  printf '%s\r\n' \
    'full address:s:remote.example.test' \
    'gatewayhostname:s:gateway.example.test' \
    'gatewayaccesstoken:s:one-time-token' \
    'gatewaycredentialssource:i:5' \
    'enablecredsspsupport:i:0' \
    'authentication level:i:0' >"$rdp_file"

  run env PATH="$fake_bin:$PATH" \
    XDG_CONFIG_HOME="$config_home" LD_LIBRARY_PATH= \
    XDG_RUNTIME_DIR="$runtime_dir" \
    DOT_TEST_REMMINA_CLIENT="$captured_client" \
    DOT_TEST_REMMINA_PROFILE="$captured_profile" \
    DOT_REMMINA_CONFIGURE="$fake_configure" \
    "$BATS_TEST_DIRNAME/../config/rdp/dot-remmina-f5" "$rdp_file"

  [ "$status" -eq 0 ]
  grep -Fxq -- "--gapplication-app-id=org.remmina.Remmina.F5" "$captured_client"
  grep -Fxq "$freerdp_lib" "$captured_client"
  grep -Fxq "server=remote.example.test" "$captured_profile"
  grep -Fxq "gateway_server=gateway.example.test" "$captured_profile"
  grep -Fxq "gatewayaccesstoken=one-time-token" "$captured_profile"
  grep -Fxq "username=f5-session" "$captured_profile"
  grep -Fxq "password=" "$captured_profile"
  grep -Fxq "allow_empty_pass=1" "$captured_profile"
  grep -Fxq "resolution_mode=0" "$captured_profile"
  grep -Fxq "keyboard_grab=1" "$captured_profile"
  grep -Fxq "disableclipboard=0" "$captured_profile"
  grep -Fxq "sharewebauthn=1" "$captured_profile"
  grep -Fxq "sound=local" "$captured_profile"
  grep -Fxq "microphone=sys:pulse" "$captured_profile"
  grep -Fxq "resolution_width=2880" "$captured_profile"
  grep -Fxq "resolution_height=1800" "$captured_profile"
  grep -Fxq "scale=1" "$captured_profile"
  grep -Fxq "viewmode=4" "$captured_profile"
  grep -Fxq "quality=9" "$captured_profile"
  grep -Fxq "cert_ignore=0" "$captured_profile"
  [ -z "$(find "$runtime_dir" -name '*.remmina' -print -quit)" ]
}

@test "dot-remmina-f5 requests the live primary display geometry and scale" {
  export XDG_CONFIG_HOME="$BATS_TEST_TMPDIR/config"
  fake_bin="$BATS_TEST_TMPDIR/desktop-remmina-bin"
  fake_configure="$BATS_TEST_TMPDIR/desktop-configure-remmina"
  captured_profile="$BATS_TEST_TMPDIR/desktop-remmina-profile"
  runtime_dir="$BATS_TEST_TMPDIR/desktop-runtime"
  captured_configure="$BATS_TEST_TMPDIR/desktop-configure-argv"
  fake_kscreen="$BATS_TEST_TMPDIR/kscreen-doctor"
  rdp_file="$BATS_TEST_TMPDIR/desktop-f5-launch.rdp"
  mkdir -p "$fake_bin" "$runtime_dir"
  printf '#!/bin/sh\ncp "$2" "$DOT_TEST_REMMINA_PROFILE"\n' >"$fake_bin/remmina"
  chmod +x "$fake_bin/remmina"
  printf '#!/bin/sh\nprintf "%%s\\n" "$@" >"$DOT_TEST_CONFIGURE_ARGV"\n' >"$fake_configure"
  chmod +x "$fake_configure"
  printf '%s\n' \
    '#!/bin/sh' \
    'printf '\''%s\n'\'' '\''{"outputs":[{"connected":true,"enabled":true,"primary":true,"scale":1.45,"currentModeId":"4","modes":[{"id":"4","size":{"width":3840,"height":2160}}]}]}'\''' \
    >"$fake_kscreen"
  chmod +x "$fake_kscreen"
  printf '%s\r\n' \
    'full address:s:remote.example.test' \
    'gatewayhostname:s:gateway.example.test' \
    'gatewayaccesstoken:s:one-time-token' >"$rdp_file"

  run env PATH="$fake_bin:$PATH" \
    XDG_RUNTIME_DIR="$runtime_dir" \
    DOT_TEST_REMMINA_PROFILE="$captured_profile" \
    DOT_TEST_CONFIGURE_ARGV="$captured_configure" \
    DOT_REMMINA_CONFIGURE="$fake_configure" \
    DOT_KSCREEN_DOCTOR="$fake_kscreen" \
    "$BATS_TEST_DIRNAME/../config/rdp/dot-remmina-f5" "$rdp_file"

  [ "$status" -eq 0 ]
  grep -Fxq "username=" "$captured_profile"
  ! grep -q '^allow_empty_pass=' "$captured_profile"
  grep -Fxq "resolution_width=3840" "$captured_profile"
  grep -Fxq "resolution_height=2160" "$captured_profile"
  [ "$(cat "$captured_configure")" = $'--desktop-scale\n145\n--device-scale\n140' ]
}

@test "Reminenow prefers an external display and keeps personal preferences separate" {
  export XDG_CONFIG_HOME="$BATS_TEST_TMPDIR/config"
  export XDG_RUNTIME_DIR="$BATS_TEST_TMPDIR/runtime"
  export DOT_REMMINA_CONFIGURE="$BATS_TEST_DIRNAME/../config/rdp/configure-remmina"
  export DOT_KSCREEN_DOCTOR="$BATS_TEST_TMPDIR/kscreen-doctor"
  export DOT_REMINENOW_CLIENT="$BATS_TEST_TMPDIR/reminenow"
  export DOT_TEST_PROFILE="$BATS_TEST_TMPDIR/result"
  mkdir -p "$XDG_CONFIG_HOME"/{remmina,reminenow,dotfiles/remmina-freerdp} "$XDG_RUNTIME_DIR"
  touch "$XDG_CONFIG_HOME/dotfiles/remmina-freerdp/libfreerdp-client3.so.3"
  printf 'untouched\n' >"$XDG_CONFIG_HOME/remmina/remmina.pref"
  printf '[remmina_pref]\nshortcutkey_minimize=99\n' >"$XDG_CONFIG_HOME/reminenow/remmina.pref"
  cat >"$DOT_KSCREEN_DOCTOR" <<'KSCREEN'
#!/bin/sh
echo '{"outputs":[{"name":"eDP-1","connected":true,"enabled":true,"priority":1,"scale":1.75,"currentModeId":"1","modes":[{"id":"1","size":{"width":2880,"height":1800}}]},{"name":"HDMI-A-2","connected":true,"enabled":true,"priority":2,"scale":1.5,"currentModeId":"5","modes":[{"id":"5","size":{"width":3840,"height":2160}}]}]}'
KSCREEN
  cat >"$DOT_REMINENOW_CLIENT" <<'CLIENT'
#!/bin/sh
set -eu
[ "$#" -eq 2 ] && [ "$1" = --connect ] || exit 7
[ "$(stat -c %a "$2")" = 600 ]
[ -z "${LD_LIBRARY_PATH:-}" ]
cp "$2" "$DOT_TEST_PROFILE"
rm "$2"
CLIENT
  chmod +x "$DOT_KSCREEN_DOCTOR" "$DOT_REMINENOW_CLIENT"
  launch="$BATS_TEST_DIRNAME/../config/rdp/dot-remmina-f5"
  download="$BATS_TEST_TMPDIR/Work file.rdp"
  printf '%s\r\n' 'full address:s:host.example.test' 'gatewayhostname:s:gateway.example.test' \
    'gatewayaccesstoken:s:test-only' 'gatewaycredentialssource:i:5' 'enablecredsspsupport:i:0' >"$download"
  run env LD_LIBRARY_PATH= "$launch" --reminenow "$download"
  [ "$status" -eq 0 ]
  [[ "$output" != *test-only* ]]
  for entry in resolution_width=3840 resolution_height=2160 sharewebauthn=1 \
      reminenow_transient=1 allow_empty_pass=1 cert_ignore=0 ignore-tls-errors=0; do
    grep -Fxq "$entry" "$DOT_TEST_PROFILE"
  done
  grep -Fxq 'rdp_desktopScaleFactor=150' "$XDG_CONFIG_HOME/reminenow/remmina.pref"
  grep -Fxq 'shortcutkey_minimize=99' "$XDG_CONFIG_HOME/reminenow/remmina.pref"
  [ "$(cat "$XDG_CONFIG_HOME/remmina/remmina.pref")" = untouched ]
  [ -z "$(find "$XDG_RUNTIME_DIR" -name '*.remmina' -print -quit)" ]
  run env DOT_REMINENOW_CLIENT="$BATS_TEST_TMPDIR/missing" "$launch" --reminenow "$download"
  [ "$status" -ne 0 ]
  [ -e "$download" ]
}

@test "work portal preserves the first field and non-ASCII names in Windows downloads" {
  export XDG_RUNTIME_DIR="$BATS_TEST_TMPDIR/run"
  export XDG_CONFIG_HOME="$BATS_TEST_TMPDIR/config"
  export DOT_REMMINA_CONFIGURE=/usr/bin/true
  export DOT_KSCREEN_DOCTOR=/usr/bin/false
  export DOT_REMINENOW_CLIENT="$BATS_TEST_TMPDIR/reminenow"
  export DOT_REMMINA_F5_HELPER="$BATS_TEST_DIRNAME/../config/rdp/dot-remmina-f5"
  export PATH="$BATS_TEST_TMPDIR:$PATH"
  mkdir -p "$XDG_RUNTIME_DIR"
  launcher="$DOT_REMMINA_F5_HELPER"
  download="$BATS_TEST_TMPDIR/Work file.rdp"
  printf '#!/bin/sh\nexit 9\n' >"$BATS_TEST_TMPDIR/sdl-freerdp"
  printf '#!/bin/sh\ngrep "^server=" "$2"\nrm "$2"\n' >"$DOT_REMINENOW_CLIENT"
  chmod +x "$DOT_REMINENOW_CLIENT" "$BATS_TEST_TMPDIR/sdl-freerdp"
  for encoding in utf-16 utf-16-le utf-8-sig; do
    for first in token target; do
      python3 - "$download" "$encoding" "$first" <<'PYDATA'
from pathlib import Path
import sys
fields = ["full address:s:café.example.test", "gatewayhostname:s:gw.example.test", "gatewayaccesstoken:s:fixture"]
if sys.argv[3] == "token":
    fields.reverse()
Path(sys.argv[1]).write_bytes(("\r\n".join(fields) + "\r\n" + "extra:s:x\r\n" * 9000).encode(sys.argv[2]))
PYDATA
      touch "$XDG_RUNTIME_DIR/reminenow-next-f5"
      run "$launcher" "$download"
      [ "$status" -eq 0 ]
      [ "$output" = "server=café.example.test" ]
    done
  done
}

@test "one work launch opt-in expires and never changes the normal desktop handler" {
  export XDG_RUNTIME_DIR="$BATS_TEST_TMPDIR/run"
  export XDG_CONFIG_HOME="$BATS_TEST_TMPDIR/config"
  export DOT_REMMINA_CONFIGURE=/usr/bin/true
  export DOT_KSCREEN_DOCTOR=/usr/bin/false
  export DOT_REMINENOW_CLIENT="$BATS_TEST_TMPDIR/reminenow"
  export DOT_REMMINA_F5_HELPER="$BATS_TEST_DIRNAME/../config/rdp/dot-remmina-f5"
  export PATH="$BATS_TEST_TMPDIR:$PATH"
  mkdir -p "$XDG_RUNTIME_DIR"
  ticket="$XDG_RUNTIME_DIR/reminenow-next-f5"
  launcher="$DOT_REMMINA_F5_HELPER"
  download="$BATS_TEST_TMPDIR/test.rdp"
  printf '%s\n' 'full address:s:pc.example.test' 'gatewayhostname:s:gw.example.test' \
    'gatewayaccesstoken:s:fixture' >"$download"
  for client in remmina reminenow; do
    printf '#!/bin/sh\nbasename "$0"\nrm "$2"\n' >"$BATS_TEST_TMPDIR/$client"
    chmod +x "$BATS_TEST_TMPDIR/$client"
  done
  touch "$ticket"
  printf '%s\n' 'gatewayaccesstoken:s:incomplete' >"$BATS_TEST_TMPDIR/invalid.rdp"
  run "$launcher" "$BATS_TEST_TMPDIR/invalid.rdp"
  [ "$status" -ne 0 ]
  [ -f "$ticket" ]
  run "$launcher" "$download"
  [ "$status" -eq 0 ] && [ "$output" = reminenow ]
  [ ! -e "$ticket" ]
  run "$launcher" "$download"
  [ "$status" -eq 0 ] && [ "$output" = remmina ]
  touch -d '11 minutes ago' "$ticket"
  run "$launcher" "$download"
  [ "$status" -eq 0 ] && [ "$output" = remmina ]
  [ ! -e "$ticket" ]
}

@test "persistent work preference routes every portal download to Reminenow until removed" {
  export XDG_RUNTIME_DIR="$BATS_TEST_TMPDIR/run"
  export XDG_CONFIG_HOME="$BATS_TEST_TMPDIR/config"
  export DOT_REMMINA_CONFIGURE=/usr/bin/true
  export DOT_KSCREEN_DOCTOR=/usr/bin/false
  export DOT_REMINENOW_CLIENT="$BATS_TEST_TMPDIR/reminenow"
  export DOT_REMMINA_F5_HELPER="$BATS_TEST_DIRNAME/../config/rdp/dot-remmina-f5"
  export PATH="$BATS_TEST_TMPDIR:$PATH"
  mkdir -p "$XDG_RUNTIME_DIR" "$XDG_CONFIG_HOME/dotfiles"
  launcher="$DOT_REMMINA_F5_HELPER"
  for client in remmina reminenow; do
    printf '#!/bin/sh\nbasename "$0"\nrm "$2"\n' >"$BATS_TEST_TMPDIR/$client"
    chmod +x "$BATS_TEST_TMPDIR/$client"
  done
  touch "$XDG_CONFIG_HOME/dotfiles/reminenow-default"
  for n in 1 2 3; do
    expected=reminenow
    if [ "$n" = 3 ]; then
      rm "$XDG_CONFIG_HOME/dotfiles/reminenow-default"
      expected=remmina
    fi
    download="$BATS_TEST_TMPDIR/work-$n.rdp"
    printf '%s\n' 'full address:s:pc.example.test' 'gatewayhostname:s:gw.example.test' \
      "gatewayaccesstoken:s:fixture-$n" >"$download"
    run "$launcher" "$download"
    [ "$status" -eq 0 ]
    [ "$output" = "$expected" ]
  done
}

setup_rdp_cleanup() {
  export XDG_CONFIG_HOME="$BATS_TEST_TMPDIR/config"
  local fake_bin="$BATS_TEST_TMPDIR/bin"
  export DOT_TEST_DOWNLOADS="$BATS_TEST_TMPDIR/My Downloads"
  export DOT_TEST_TIMER="$BATS_TEST_TMPDIR/timer"
  export XDG_RUNTIME_DIR="$BATS_TEST_TMPDIR/runtime"
  export DOT_REMMINA_CONFIGURE="$fake_bin/configure-remmina"
  export DOT_KSCREEN_DOCTOR="$fake_bin/unavailable"
  export PATH="$fake_bin:$PATH"
  mkdir -p "$fake_bin" "$DOT_TEST_DOWNLOADS" "$XDG_RUNTIME_DIR"
  printf '#!/bin/sh\nexit 0\n' >"$DOT_REMMINA_CONFIGURE"
  printf '#!/bin/sh\nexit "${DOT_TEST_REMMINA_STATUS:-0}"\n' >"$fake_bin/remmina"
  printf '#!/bin/sh\nprintf "%%s\\n" "$DOT_TEST_DOWNLOADS"\n' >"$fake_bin/xdg-user-dir"
  printf '#!/bin/bash\nprintf "%%s\\0" "$@" >"$DOT_TEST_TIMER"\n' >"$fake_bin/systemd-run"
  chmod +x "$fake_bin/"*
  launcher="$BATS_TEST_DIRNAME/../config/rdp/dot-remmina-f5"
  rdp_file="$DOT_TEST_DOWNLOADS/work %n \$HOME.rdp"
  printf '%s\n' \
    'full address:s:remote.example.test' \
    'gatewayhostname:s:gateway.example.test' \
    'gatewayaccesstoken:s:one-time-token' >"$rdp_file"
}

@test "F5 cleanup schedules a one-shot timer for the original download" {
  setup_rdp_cleanup
  run "$launcher" "$rdp_file"
  [ "$status" -eq 0 ]
  [ -f "$rdp_file" ]
  mapfile -d '' -t timer <"$DOT_TEST_TIMER"
  [ "${timer[3]}" = "--on-active=30min" ]
  [ "${timer[9]}" = "$rdp_file" ]

  # Exercise the timer command without waiting for the configured delay.
  run "${timer[@]:6}"
  [ "$status" -eq 0 ]
  [ ! -e "$rdp_file" ]
}

@test "F5 cleanup preserves a moved download and its same-name replacement" {
  setup_rdp_cleanup
  run "$launcher" "$rdp_file"
  [ "$status" -eq 0 ]
  mapfile -d '' -t timer <"$DOT_TEST_TIMER"
  mv -- "$rdp_file" "$BATS_TEST_TMPDIR/keep.rdp"
  cp -- "$BATS_TEST_TMPDIR/keep.rdp" "$rdp_file"

  run "${timer[@]:6}"
  [ "$status" -eq 0 ]
  [ -f "$BATS_TEST_TMPDIR/keep.rdp" ]
  [ -f "$rdp_file" ]
}

@test "F5 cleanup skips failed launches and files outside Downloads" {
  setup_rdp_cleanup
  run env DOT_TEST_REMMINA_STATUS=1 "$launcher" "$rdp_file"
  [ "$status" -eq 1 ]
  [ -f "$rdp_file" ]
  [ ! -e "$DOT_TEST_TIMER" ]

  mv -- "$rdp_file" "$BATS_TEST_TMPDIR/keep.rdp"
  ln -s -- "$BATS_TEST_TMPDIR/keep.rdp" "$rdp_file"
  run "$launcher" "$rdp_file"
  [ "$status" -eq 0 ]
  [ ! -e "$DOT_TEST_TIMER" ]
  run "$launcher" "$BATS_TEST_TMPDIR/keep.rdp"
  [ "$status" -eq 0 ]
  [ -f "$BATS_TEST_TMPDIR/keep.rdp" ]
  [ ! -e "$DOT_TEST_TIMER" ]
}

@test "Codex installer accepts a managed stable-channel release" {
  release="9.8.7"
  fake_home="$BATS_TEST_TMPDIR/codex-home"
  fake_release="$fake_home/.codex/packages/standalone/releases/$release/bin"
  mkdir -p "$fake_release" "$fake_home/.local/bin"
  printf '#!/bin/sh\nprintf "codex-cli %s\\n" "%s"\n' "$release" "$release" >"$fake_release/codex"
  chmod +x "$fake_release/codex"
  ln -s "$fake_release/codex" "$fake_home/.local/bin/codex"

  run env -u CODEX_HOME -u CODEX_INSTALL_DIR HOME="$fake_home" \
    "$BATS_TEST_DIRNAME/../scripts/install-codex" --check
  [ "$status" -eq 0 ]
  [[ "$output" == *"Codex CLI $release is installed"* ]]
}

@test "transcribe installer downloads and verifies the latest public release" {
  fake_home="$BATS_TEST_TMPDIR/transcribe-home"
  fake_release="$BATS_TEST_TMPDIR/transcribe-linux-x64"
  mkdir -p "$fake_home"
  printf '#!/bin/sh\nprintf "transcribe 2.0.0\\n"\n' >"$fake_release"
  chmod +x "$fake_release"
  release_hash="$(sha256sum "$fake_release" | cut -d' ' -f1)"
  printf '{"tag_name":"v2.0.0"}\n' >"$fake_home/latest.json"

  run env HOME="$fake_home" \
    XDG_DATA_HOME="$fake_home/data" \
    XDG_BIN_HOME="$fake_home/bin" \
    TRANSCRIBE_RELEASE_URL="file://$fake_release" \
    TRANSCRIBE_RELEASE_METADATA_URL="file://$fake_home/latest.json" \
    TRANSCRIBE_EXPECTED_SHA256="$release_hash" \
    "$BATS_TEST_DIRNAME/../scripts/install-transcribe" --install
  [ "$status" -eq 0 ]
  [[ "$output" == *"DovieW/transcribe-cli"* ]]
  [ -L "$fake_home/bin/transcribe" ]

  run env HOME="$fake_home" \
    XDG_DATA_HOME="$fake_home/data" \
    XDG_BIN_HOME="$fake_home/bin" \
    TRANSCRIBE_RELEASE_METADATA_URL="file://$fake_home/latest.json" \
    TRANSCRIBE_EXPECTED_SHA256="$release_hash" \
    "$BATS_TEST_DIRNAME/../scripts/install-transcribe" --check
  [ "$status" -eq 0 ]
  [[ "$output" == *"public release is current"* ]]
}

@test "transcribe latest updates reject corrupt downloads and preserve the current release" {
  fake_home="$BATS_TEST_TMPDIR/transcribe-latest-home"
  fake_release="$fake_home/transcribe-linux-x64"
  mkdir -p "$fake_home"
  printf '#!/bin/sh\nprintf "transcribe 9.0.0\\n"\n' >"$fake_release"
  printf '{"tag_name":"v9.0.0"}\n' >"$fake_home/latest.json"
  printf '%s  transcribe-linux-x64\n' "$(sha256sum "$fake_release" | cut -d' ' -f1)" >"$fake_release.sha256"
  export XDG_DATA_HOME="$fake_home/data" XDG_BIN_HOME="$fake_home/bin"
  export TRANSCRIBE_RELEASE_METADATA_URL="file://$fake_home/latest.json"
  export TRANSCRIBE_RELEASE_URL="file://$fake_release"
  installer="$BATS_TEST_DIRNAME/../scripts/install-transcribe"
  run "$installer" --check
  [ "$status" -ne 0 ]
  [ ! -e "$fake_home/bin/transcribe" ]
  run "$installer" --update
  [ "$status" -eq 0 ]
  run "$installer" --check
  [ "$status" -eq 0 ]
  printf '{"tag_name":"v9.0.1"}\n' >"$fake_home/latest.json"
  run "$installer" --check
  [ "$status" -ne 0 ]
  printf 'corrupt download\n' >"$fake_release"
  run "$installer" --update
  [ "$status" -ne 0 ]
  [[ "$output" == *"failed checksum verification"* ]]
  [ "$("$fake_home/bin/transcribe" version)" = "transcribe 9.0.0" ]
  printf '#!/bin/sh\nprintf "transcribe 9.0.1\\n"\n' >"$fake_release"
  printf '%s  transcribe-linux-x64\n' "$(sha256sum "$fake_release" | cut -d' ' -f1)" >"$fake_release.sha256"
  run "$installer" --update
  [ "$status" -eq 0 ]
  [ "$("$fake_home/bin/transcribe" version)" = "transcribe 9.0.1" ]
  run "$installer" --check
  [ "$status" -eq 0 ]
  export TRANSCRIBE_RELEASE_METADATA_URL="file://$fake_home/missing.json"
  run "$installer" --check
  [ "$status" -ne 0 ]
  [ "$("$fake_home/bin/transcribe" version)" = "transcribe 9.0.1" ]
}

@test "transcribe activation audit reports stale processes without restarting jobs" {
  audit_root="$BATS_TEST_TMPDIR/transcribe-audit"
  mkdir -p "$audit_root/current" "$audit_root/older" "$audit_root/proc/11" "$audit_root/proc/12" "$audit_root/proc/13"
  printf 'current binary' >"$audit_root/current/transcribe"
  printf 'older binary' >"$audit_root/older/transcribe"
  ln -s "$audit_root/current/transcribe" "$audit_root/proc/11/exe"
  ln -s "$audit_root/older/transcribe" "$audit_root/proc/12/exe"
  ln -s "$audit_root/unavailable/transcribe" "$audit_root/proc/13/exe"
  sed '/^case "${1:-}"/,$d' "$BATS_TEST_DIRNAME/../scripts/install-transcribe" | \
    sed "s|/proc/\\[0-9\\]\\*|$audit_root/proc/[0-9]*|" >"$audit_root/audit.sh"
  run bash -c 'source "$1"; CURRENT="$2/current/transcribe"; report_running_versions' _ "$audit_root/audit.sh" "$audit_root"
  [ "$status" -eq 0 ]
  [[ "$output" == *"PID 12 uses an older binary"* ]]
  [[ "$output" != *"PID 11"* ]]
  [[ "$output" != *"PID 13"* ]]
  rm "$audit_root/proc/12/exe"
  run bash -c 'source "$1"; CURRENT="$2/current/transcribe"; report_running_versions' _ "$audit_root/audit.sh" "$audit_root"
  [ "$status" -eq 0 ]
  [ -z "$output" ]
}

@test "Codex installer check does not download when the CLI is missing" {
  fake_home="$BATS_TEST_TMPDIR/missing-codex-home"
  mkdir -p "$fake_home"

  run env -u CODEX_HOME -u CODEX_INSTALL_DIR HOME="$fake_home" \
    "$BATS_TEST_DIRNAME/../scripts/install-codex" --check
  [ "$status" -eq 1 ]
  [[ "$output" == *"Codex standalone CLI is missing"* ]]
}

@test "Codex ensure accepts an existing managed release without downloading" {
  fake_home="$BATS_TEST_TMPDIR/drifted-codex-home"
  fake_release="$fake_home/.codex/packages/standalone/releases/0.0.0/bin"
  mkdir -p "$fake_release" "$fake_home/.local/bin"
  printf '#!/bin/sh\nprintf "codex-cli 0.0.0\\n"\n' >"$fake_release/codex"
  chmod +x "$fake_release/codex"
  ln -s "$fake_release/codex" "$fake_home/.local/bin/codex"

  run env -u CODEX_HOME -u CODEX_INSTALL_DIR HOME="$fake_home" \
    "$BATS_TEST_DIRNAME/../scripts/install-codex" --ensure
  [ "$status" -eq 0 ]
  [[ "$output" == *"managed stable channel"* ]]
}

@test "Vite+ installer accepts a managed stable-channel release" {
  release="9.8.7"
  fake_home="$BATS_TEST_TMPDIR/vite-plus-home"
  fake_release="$fake_home/.vite-plus/$release/bin"
  mkdir -p "$fake_release" "$fake_home/.vite-plus/bin"
  printf '#!/bin/sh\nprintf "vp v%s\\n" "%s"\n' "$release" "$release" >"$fake_release/vp"
  chmod +x "$fake_release/vp"
  ln -s "$fake_home/.vite-plus/$release" "$fake_home/.vite-plus/current"
  ln -s "$fake_release/vp" "$fake_home/.vite-plus/bin/vp"
  printf '#!/bin/sh\n' >"$fake_home/.vite-plus/env"
  printf '%s\n' \
    '{"packageManagerShimModes":{"bun":"managed","npm":"managed","pnpm":"managed","yarn":"managed"}}' \
    >"$fake_home/.vite-plus/config.json"

  run env HOME="$fake_home" VP_HOME="$fake_home/.vite-plus" \
    "$BATS_TEST_DIRNAME/../scripts/install-vite-plus" --check
  [ "$status" -eq 0 ]
  [[ "$output" == *"Vite+ $release is installed from the managed stable channel"* ]]
}

@test "Herdr navigation sends Alt movement into Neovim" {
  fake_bin="$BATS_TEST_TMPDIR/herdr-bin"
  call_log="$BATS_TEST_TMPDIR/herdr-calls"
  mkdir -p "$fake_bin"
  printf '%s\n' \
    '#!/usr/bin/env bash' \
    'if [[ "$*" == "pane process-info --pane test-pane" ]]; then' \
    '  printf '\''{"result":{"process_info":{"foreground_processes":[{"name":"nvim"}]}}}\n'\''' \
    'else' \
    '  printf '\''%s\n'\'' "$*" >>"$DOT_HERDR_TEST_LOG"' \
    'fi' >"$fake_bin/herdr"
  chmod +x "$fake_bin/herdr"

  run env PATH="$fake_bin:$PATH" DOT_HERDR_TEST_LOG="$call_log" \
    HERDR_ACTIVE_PANE_ID=test-pane \
    "$BATS_TEST_DIRNAME/../config/herdr/navigate" left alt+h
  [ "$status" -eq 0 ]
  grep -Fxq 'pane send-keys test-pane alt+h' "$call_log"
}

@test "sudo-rs become plugin recognizes the wrapped PAM prompt" {
  fake_sudo="$BATS_TEST_TMPDIR/sudo-rs"
  playbook="$BATS_TEST_TMPDIR/sudo-rs.yml"
  printf '%s\n' \
    '#!/usr/bin/env bash' \
    'set -euo pipefail' \
    'prompt=' \
    'while (($#)); do' \
    '  case "$1" in' \
    '    -p|--prompt) prompt="$2"; shift 2 ;;' \
    '    -u|--user) shift 2 ;;' \
    '    -n|--non-interactive) echo "sudo-rs rejected interactive authentication" >&2; exit 1 ;;' \
    '    -H|-S|--stdin) shift ;;' \
    '    *) break ;;' \
    '  esac' \
    'done' \
    'printf "[sudo: %s] Password:" "$prompt" >&2' \
    'IFS= read -r password' \
    '[[ "$password" == test-password ]]' \
    'exec "$@"' >"$fake_sudo"
  chmod +x "$fake_sudo"
  printf '%s\n' \
    '---' \
    '- name: Exercise sudo-rs become handshake' \
    '  hosts: localhost' \
    '  gather_facts: false' \
    '  vars:' \
    '    ansible_become_password: test-password' \
    '  tasks:' \
    '    - name: Run through the emulated sudo-rs prompt' \
    '      ansible.builtin.command: id -u' \
    '      become: true' \
    '      changed_when: false' >"$playbook"

  run bash -c '
    ANSIBLE_CONFIG="$1/../ansible/ansible.cfg" \
      ANSIBLE_BECOME_PLUGINS="$1/../ansible/become_plugins" \
      ANSIBLE_BECOME_EXE="$2" \
      ANSIBLE_LOCAL_TEMP="$3" \
      ansible-playbook "$4" -i localhost, -c local --become-method sudo_rs
  ' bash "$BATS_TEST_DIRNAME" "$fake_sudo" "$BATS_TEST_TMPDIR/ansible-tmp" "$playbook"
  [ "$status" -eq 0 ]
  [[ "$output" == *"failed=0"* ]]
}

@test "ydotool receives narrow current-session uinput access" {
  grep -Fq '"acl"' "$BATS_TEST_DIRNAME/../profiles/kubuntu-laptop.yml"
  grep -Fq 'setfacl' "$BATS_TEST_DIRNAME/../ansible/tasks/copyq.yml"
  grep -Fq 'udevadm, trigger' "$BATS_TEST_DIRNAME/../ansible/tasks/copyq.yml"
  grep -Fq 'state: started' "$BATS_TEST_DIRNAME/../ansible/tasks/copyq.yml"
}

setup_imagegen_fixture() {
  imagegen_test="$BATS_TEST_TMPDIR/imagegen"
  mkdir -p "$imagegen_test/tools" "$imagegen_test/releases"
  export IMAGEGEN_FIXTURE="$imagegen_test/releases" IMAGEGEN_FIXTURE_LOG="$imagegen_test/gh.log"
  export XDG_DATA_HOME="$imagegen_test/data" XDG_BIN_HOME="$imagegen_test/bin"
  export PATH="$imagegen_test/tools:$PATH"
  unset IMAGEGEN_VERSION
  cat >"$imagegen_test/tools/gh" <<'SH'
#!/usr/bin/env bash
set -euo pipefail
printf '%s\n' "$*" >>"$IMAGEGEN_FIXTURE_LOG"
case "$1 $2" in
  'auth status') exit "${IMAGEGEN_FIXTURE_AUTH_STATUS:-0}" ;;
  'release view') cat "$IMAGEGEN_FIXTURE/latest" ;;
  'release download')
    tag="$3"; shift 3; pattern=""; destination=""
    while (($#)); do
      case "$1" in
        --repo) shift 2 ;;
        --pattern) pattern="$2"; shift 2 ;;
        --dir) destination="$2"; shift 2 ;;
        *) exit 2 ;;
      esac
    done
    cp "$IMAGEGEN_FIXTURE/$tag/$pattern" "$destination/$pattern"
    ;;
  *) exit 2 ;;
esac
SH
  chmod +x "$imagegen_test/tools/gh"
  imagegen_installer="$BATS_TEST_DIRNAME/../scripts/install-imagegen"
}

make_imagegen_release() {
  local version="$1"
  mkdir -p "$IMAGEGEN_FIXTURE/v$version"
  printf '#!/bin/sh\nprintf "imagegen %s\\n"\n' "$version" >"$IMAGEGEN_FIXTURE/v$version/imagegen-linux-x64"
  chmod +x "$IMAGEGEN_FIXTURE/v$version/imagegen-linux-x64"
  (cd "$IMAGEGEN_FIXTURE/v$version" && sha256sum imagegen-linux-x64 >SHA256SUMS)
  printf 'v%s\n' "$version" >"$IMAGEGEN_FIXTURE/latest"
}

@test "imagegen private release install and read-only check use authenticated assets" {
  setup_imagegen_fixture
  make_imagegen_release 9.0.0
  run "$imagegen_installer" --check
  [ "$status" -ne 0 ]
  [ ! -e "$XDG_BIN_HOME/imagegen" ]
  run "$imagegen_installer" --install
  [ "$status" -eq 0 ]
  [ -L "$XDG_BIN_HOME/imagegen" ]
  [ "$("$XDG_BIN_HOME/imagegen" --version)" = "imagegen 9.0.0" ]
  : >"$IMAGEGEN_FIXTURE_LOG"
  run "$imagegen_installer" --check
  [ "$status" -eq 0 ]
  [[ "$output" == *"installed and checksum verified"* ]]
  ! grep -q -- '--pattern imagegen-linux-x64' "$IMAGEGEN_FIXTURE_LOG"
  run "$imagegen_installer" --update
  [ "$status" -eq 0 ]
  export IMAGEGEN_FIXTURE_AUTH_STATUS=1
  run "$imagegen_installer" --check
  [ "$status" -ne 0 ]
  [[ "$output" == *"gh auth login"* ]]
  [ "$("$XDG_BIN_HOME/imagegen" --version)" = "imagegen 9.0.0" ]
}

@test "imagegen rejects corrupt downloads and mismatched versions without replacing current" {
  setup_imagegen_fixture
  make_imagegen_release 9.0.0
  run "$imagegen_installer" --install
  [ "$status" -eq 0 ]
  make_imagegen_release 9.0.1
  printf 'corrupt\n' >"$IMAGEGEN_FIXTURE/v9.0.1/imagegen-linux-x64"
  run "$imagegen_installer" --update
  [ "$status" -ne 0 ]
  [[ "$output" == *"failed checksum verification"* ]]
  [ "$("$XDG_BIN_HOME/imagegen" --version)" = "imagegen 9.0.0" ]
  printf '#!/bin/sh\nprintf "imagegen 7.0.0\\n"\n' >"$IMAGEGEN_FIXTURE/v9.0.1/imagegen-linux-x64"
  (cd "$IMAGEGEN_FIXTURE/v9.0.1" && sha256sum imagegen-linux-x64 >SHA256SUMS)
  run "$imagegen_installer" --update
  [ "$status" -ne 0 ]
  [[ "$output" == *"version mismatch"* ]]
  [ "$("$XDG_BIN_HOME/imagegen" --version)" = "imagegen 9.0.0" ]
  make_imagegen_release 9.0.1
  run "$imagegen_installer" --update
  [ "$status" -eq 0 ]
  [ "$("$XDG_BIN_HOME/imagegen" --version)" = "imagegen 9.0.1" ]
  export IMAGEGEN_VERSION=9.0.0
  run "$imagegen_installer" --update
  [ "$status" -eq 0 ]
  [ "$("$XDG_BIN_HOME/imagegen" --version)" = "imagegen 9.0.0" ]
}

@test "imagegen activation audit distinguishes current stale inactive and unavailable processes" {
  audit_root="$BATS_TEST_TMPDIR/imagegen-audit"
  mkdir -p "$audit_root/current" "$audit_root/older" "$audit_root/proc/11" "$audit_root/proc/12" "$audit_root/proc/13"
  printf 'current binary' >"$audit_root/current/imagegen"
  printf 'older binary' >"$audit_root/older/imagegen"
  ln -s "$audit_root/current/imagegen" "$audit_root/proc/11/exe"
  ln -s "$audit_root/older/imagegen" "$audit_root/proc/12/exe"
  ln -s "$audit_root/missing/imagegen" "$audit_root/proc/13/exe"
  sed '/^case "${1:-}"/,$d' "$BATS_TEST_DIRNAME/../scripts/install-imagegen" | \
    sed "s|/proc/\\[0-9\\]\\*|$audit_root/proc/[0-9]*|" >"$audit_root/audit.sh"
  run bash -c 'source "$1"; CURRENT="$2/current/imagegen"; report_running_versions' _ "$audit_root/audit.sh" "$audit_root"
  [ "$status" -eq 0 ]
  [[ "$output" == *"PID 12 uses an older binary"* ]]
  [[ "$output" == *"Cannot inspect running imagegen PID 13"* ]]
  [[ "$output" != *"PID 11"* ]]
  [[ "$output" == *"No jobs were restarted"* ]]
  rm -r "$audit_root/proc/12" "$audit_root/proc/13"
  run bash -c 'source "$1"; CURRENT="$2/current/imagegen"; report_running_versions' _ "$audit_root/audit.sh" "$audit_root"
  [ "$status" -eq 0 ]
  [ -z "$output" ]
  rm -r "$audit_root/proc/11"
  run bash -c 'source "$1"; CURRENT="$2/current/imagegen"; report_running_versions' _ "$audit_root/audit.sh" "$audit_root"
  [ "$status" -eq 0 ]
  [ -z "$output" ]
}

@test "imagegen first-use launcher installs correctly when invoked through the shell-profile symlink" {
  setup_imagegen_fixture
  make_imagegen_release 9.0.0
  mkdir -p "$XDG_BIN_HOME"
  ln -s "$BATS_TEST_DIRNAME/../config/imagegen/imagegen" "$XDG_BIN_HOME/imagegen"
  run "$XDG_BIN_HOME/imagegen" --version
  [ "$status" -eq 0 ]
  [[ "$output" == *"Installing the managed imagegen application for first use"* ]]
  [ "${lines[${#lines[@]}-1]}" = "imagegen 9.0.0" ]
  [ -x "$XDG_DATA_HOME/dotfiles/imagegen/current/imagegen" ]
}

@test "Git Bash keeps interactive shortcuts without loading heavy integrations" {
  run env HOME="$BATS_TEST_TMPDIR" OSTYPE=msys bash --noprofile --norc -ic '
    set -e
    clip.exe() { command cat; }
    cygpath() { printf "%s\n" "$2"; }
    source "$1"
    source "$1"
    [[ -n $XDG_STATE_HOME ]]
    [[ ${BASH_ALIASES[ll]} == "ls -hlAF" ]]
    [[ ${BASH_ALIASES[ls]-} != eza ]]
    [[ -z ${PROMPT_COMMAND-} ]]
    ! declare -F search
    [[ $(type -t cr) == function && $(type -t cop) == function ]]
    [[ $(type -t mrg) == alias ]]
    ! declare -F __dot_bash_prompt
    ! declare -F z
    mkdir "$HOME/with space"
    cdcyg "$HOME/with space"
    printf "raw data" > "file name.md"
    [[ $(cclip "file name.md") == "raw data" ]]
    if cclip "missing file"; then exit 1; fi
  ' _ "$BATS_TEST_DIRNAME/../config/shell/git-bash.sh"
  [ "$status" -eq 0 ]
}

@test "Git Bash does nothing in a noninteractive script" {
  run bash --noprofile --norc -c 'source "$1"; ! declare -F cclip' _ "$BATS_TEST_DIRNAME/../config/shell/git-bash.sh"
  [ "$status" -eq 0 ]
}

@test "interactive Bash keeps the zoxide hook after the custom prompt" {
  mkdir -p "$BATS_TEST_TMPDIR/bin"
  cat >"$BATS_TEST_TMPDIR/bin/zoxide" <<'STUB'
#!/bin/bash
[[ $* == 'init bash' ]] || exit 1
echo 'PROMPT_COMMAND="${PROMPT_COMMAND};__zoxide_hook"'
STUB
  chmod +x "$BATS_TEST_TMPDIR/bin/zoxide"
  run env HOME="$BATS_TEST_TMPDIR" PATH="$BATS_TEST_TMPDIR/bin:$PATH" DOTFILES_ROOT="$BATS_TEST_DIRNAME/.." \
    bash --noprofile --rcfile "$BATS_TEST_DIRNAME/../config/shell/bashrc" \
    -ic '[[ $PROMPT_COMMAND == "__dot_bash_prompt_command;__zoxide_hook" ]]'
  [ "$status" -eq 0 ]
}

@test "external deb provisioning skips equal and newer installed packages" {
  export XDG_CACHE_HOME="$BATS_TEST_TMPDIR/cache"
  export PATH="$BATS_TEST_TMPDIR:$PATH"
  local resolver="$BATS_TEST_DIRNAME/../scripts/fetch-external-deb"
  local asset="$XDG_CACHE_HOME/dotfiles/debs/Bitwarden-2.0-amd64.deb"
  mkdir -p "$(dirname "$asset")"
  printf test >"$asset"
  export DIGEST
  DIGEST=$(sha256sum "$asset" | cut -d' ' -f1)
  cat >"$BATS_TEST_TMPDIR/gh" <<'SH'
#!/bin/sh
echo '[{"assets":[{"name":"Bitwarden-2.0-amd64.deb","digest":"sha256:'"$DIGEST"'"}]}]'
SH
  printf '#!/bin/sh\necho 2.0\n' >"$BATS_TEST_TMPDIR/dpkg-deb"
  printf '#!/bin/sh\necho "$INSTALLED"\n' >"$BATS_TEST_TMPDIR/dpkg-query"
  chmod +x "$BATS_TEST_TMPDIR"/{gh,dpkg-deb,dpkg-query}
  for version in 2.0 2.1 1:1.0; do
    run env INSTALLED="installed $version" "$resolver" bitwarden --if-newer
    [ "$status" -eq 0 ] && [ -z "$output" ] || return 1
  done
  for state in "installed 1.9" "config-files 2.0" ""; do
    run env INSTALLED="$state" "$resolver" bitwarden --if-newer
    [ "$status" -eq 0 ] && [ "$output" = "$asset" ] || return 1
  done
  run env INSTALLED="installed 2.1" "$resolver" bitwarden
  [ "$status" -eq 0 ]
  [ "$output" = "$asset" ]
}
