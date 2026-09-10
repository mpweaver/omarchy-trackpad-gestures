#!/usr/bin/env bash
set -euo pipefail

# Both the caller and the installed tree must refer to one reviewed commit.
if [[ $# != 2 || $1 != --commit || ! $2 =~ ^[0-9a-f]{40}$ ]]; then
  echo "Usage: bash install.sh --commit <reviewed-full-40-character-commit>" >&2
  exit 2
fi
reviewed_commit=$2
source_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)

verify_checkout() {
  local directory=$1 actual status
  actual=$(git -C "$directory" rev-parse --verify HEAD) || return 1
  [[ $actual == "$reviewed_commit" ]] || {
    echo "Checkout does not match reviewed commit $reviewed_commit: $directory" >&2
    return 1
  }
  status=$(git -C "$directory" status --porcelain --untracked-files=all) || return 1
  [[ -z $status ]] || {
    echo "Refusing a modified checkout: $directory" >&2
    return 1
  }
}

command -v git >/dev/null || { echo "Missing required command: git" >&2; exit 1; }
# A downloaded standalone script cannot identify or pin its source tree.
[[ -d $source_dir/.git || -f $source_dir/.git ]] || {
  echo "Run install.sh from the reviewed Git checkout; standalone downloads are unsupported." >&2
  exit 1
}
verify_checkout "$source_dir"

plugin_id="user.trackpad-gestures"
plugin_dir="${XDG_CONFIG_HOME:-$HOME/.config}/omarchy/plugins/$plugin_id"
hypr_input="${XDG_CONFIG_HOME:-$HOME/.config}/hypr/input.lua"
shell_config="${XDG_CONFIG_HOME:-$HOME/.config}/omarchy/shell.json"
stamp=$(date +%Y%m%d-%H%M%S)

for command_name in jq hyprctl omarchy-shell; do
  command -v "$command_name" >/dev/null 2>&1 || {
    echo "Missing required command: $command_name" >&2
    exit 1
  }
done

[[ -f $hypr_input ]] || {
  echo "Missing Omarchy Hyprland input file: $hypr_input" >&2
  exit 1
}
[[ -f $shell_config ]] || {
  echo "Missing Omarchy shell configuration: $shell_config" >&2
  exit 1
}

# Install only from the verified local checkout. The plugin manager clones its
# detached HEAD, so it never resolves mutable upstream main during installation.
if [[ ! -f $plugin_dir/manifest.json ]]; then
  if [[ -e $plugin_dir || -L $plugin_dir ]]; then
    echo "Plugin directory exists without a manifest: $plugin_dir" >&2
    exit 1
  fi
  if [[ ${XDG_CONFIG_HOME:-$HOME/.config} != "$HOME/.config" ]]; then
    echo "Automatic download requires XDG_CONFIG_HOME to be unset or set to $HOME/.config." >&2
    echo "For a custom config directory, clone the reviewed commit into $plugin_dir first." >&2
    exit 1
  fi
  command -v omarchy >/dev/null || { echo "Missing required command: omarchy" >&2; exit 1; }
  # Requiring detached HEAD avoids a local branch moving during plugin-add.
  if git -C "$source_dir" symbolic-ref -q HEAD >/dev/null; then
    echo "Detach the reviewed checkout before installation: git checkout --detach $reviewed_commit" >&2
    exit 1
  fi
  omarchy plugin add "$source_dir" --yes
  verify_checkout "$plugin_dir"
  # The source is a temporary local checkout; keep future explicit fetches usable.
  git -C "$plugin_dir" remote set-url origin https://github.com/mpweaver/omarchy-trackpad-gestures.git
fi

# Refuse existing or newly installed code that differs from the reviewed tree.
verify_checkout "$plugin_dir"

# A failed or incomplete plugin download must never reach the config writes.
jq -e --arg id "$plugin_id" '.id == $id' "$plugin_dir/manifest.json" >/dev/null || {
  echo "Missing or invalid Trackpad Gestures manifest: $plugin_dir/manifest.json" >&2
  exit 1
}
for helper in apply-gestures.sh screenshot-editor.sh uninstall.sh; do
  [[ -f $plugin_dir/$helper ]] || {
    echo "Incomplete plugin checkout: missing $helper" >&2
    exit 1
  }
done

cp -a "$hypr_input" "$hypr_input.bak.trackpad-gestures.$stamp"
cp -a "$shell_config" "$shell_config.bak.trackpad-gestures.$stamp"

if ! grep -Fq -- '-- user.trackpad-gestures:start' "$hypr_input"; then
  {
    printf '\n%s\n' '-- user.trackpad-gestures:start'
    printf '%s\n' 'local trackpad_config_home = os.getenv("XDG_CONFIG_HOME")'
    printf '%s\n' 'if not trackpad_config_home or trackpad_config_home == "" then trackpad_config_home = os.getenv("HOME") .. "/.config" end'
    printf '%s\n' 'local trackpad_gesture_config = trackpad_config_home .. "/hypr/gestures-generated.lua"'
    printf '%s\n' 'local trackpad_gesture_loader = loadfile(trackpad_gesture_config)'
    printf '%s\n' 'if trackpad_gesture_loader then trackpad_gesture_loader() end'
    printf '%s\n' '-- user.trackpad-gestures:end'
  } >> "$hypr_input"
fi

shell_tmp=$(mktemp -- "$shell_config.tmp.trackpad-gestures.XXXXXXXXXX")
trap 'rm -f -- "$shell_tmp"' EXIT
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM
jq '
  if any(.bar.layout.right[]?; .id == "user.trackpad-gestures") then .
  else .bar.layout.right += [{"id":"user.trackpad-gestures"}]
  end
' "$shell_config" > "$shell_tmp"
chmod --reference="$shell_config" -- "$shell_tmp"
mv -fT -- "$shell_tmp" "$shell_config"

chmod +x "$plugin_dir/apply-gestures.sh" "$plugin_dir/screenshot-editor.sh" "$plugin_dir/uninstall.sh"
omarchy-shell shell rescanPlugins || true
hyprctl reload >/dev/null

errors=$(hyprctl configerrors)
if [[ -n $errors ]]; then
  printf '%s\n' "$errors" >&2
  exit 1
fi

echo "Trackpad Gestures installed. Click its trackpad icon in the bar to configure it."
