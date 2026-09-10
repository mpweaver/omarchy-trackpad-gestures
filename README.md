# Omarchy Trackpad Gestures

A Quickshell bar widget for configuring Hyprland trackpad gestures on Omarchy.

![Trackpad Gestures configuration panel](assets/trackpad-gestures-preview.png)

The popup configures 2-, 3-, and 4-finger swipes and pinches, toggles all gestures, changes click/tap mappings, and assigns a trackpad click to screenshots or screen recording. Changes persist in `~/.config/omarchy/shell.json` and apply live through a generated `~/.config/hypr/gestures-generated.lua` file.

## Requirements

- Omarchy 4 or newer
- Hyprland 0.55 or newer with Lua configuration
- `git` and `jq`

## Install

Obtain the **full 40-character commit SHA from the marketplace review** for
this plugin. A branch name, tag, or abbreviated SHA is not a review pin.
Replace the placeholder below with that reviewed SHA before running the block.
No repository code is executed until the fetched commit is checked.

```bash
(
  set -euo pipefail
  reviewed_commit=REPLACE_WITH_REVIEWED_40_CHARACTER_COMMIT
  [[ $reviewed_commit =~ ^[0-9a-f]{40}$ ]] || {
    echo "Set reviewed_commit to the full SHA from the marketplace review." >&2
    exit 1
  }
  checkout=$(mktemp -d)
  trap 'rm -rf -- "$checkout"' EXIT
  git -C "$checkout" init -q
  git -C "$checkout" remote add origin https://github.com/mpweaver/omarchy-trackpad-gestures.git
  git -C "$checkout" fetch --depth 1 origin "$reviewed_commit"
  git -C "$checkout" checkout --detach "$reviewed_commit"
  test "$(git -C "$checkout" rev-parse HEAD)" = "$reviewed_commit"
  bash "$checkout/install.sh" --commit "$reviewed_commit"
)
```

The installer verifies the clean source checkout and installs through
`omarchy plugin add` using that **local detached checkout**, not remote HEAD.
It verifies the installed checkout matches the same commit before backing up
and modifying `input.lua` and `shell.json`. It then adds the widget and reloads
Hyprland. Standalone installer downloads are not supported.

For an existing installation, the installed commit must already match the
reviewed SHA and its working tree must be clean. A mismatch stops before
configuration writes. Repeating installation at the same SHA does not duplicate
the widget or loader. Do not substitute the latest upstream HEAD for a reviewed
SHA simply to bypass this check.

Automatic plugin registration uses Omarchy's standard `~/.config` location.
For a custom `XDG_CONFIG_HOME`, clone the repository into
`$XDG_CONFIG_HOME/omarchy/plugins/user.trackpad-gestures`, fetch and detach at
the reviewed SHA, and run that checkout's installer with `--commit` and the
same SHA. Configuration and helper paths honor that location.

## First-run preset

- All two-, three-, and four-finger swipe and pinch gestures: none
- One-finger tap: left-click
- Two-finger tap: right-click
- Three-finger tap: screenshot capture
- Screenshot editor: off

The Relative workspace action uses discrete numeric steps: swipe right advances `+1` and swipe left goes back `-1`. It moves strictly in workspace-ID order, including empty workspaces, without the stuck state of Hyprland's continuous workspace action. A live motion threshold dispatches the step before finger release so workspace changes remain responsive.

Every value can be changed from the popup after installation.

## Capture warning

Trackpads expose finger clicks as ordinary mouse buttons. Assigning two-finger click or the lower-right button area to capture replaces normal right-click. Assigning three-finger click replaces normal middle-click.

When the screenshot-editor toggle is enabled, the plugin uses `omarchy-screenshot-edit` if installed and otherwise opens Omarchy's standard smart screenshot flow.

## Update

Obtain the newly reviewed full commit SHA. Preserve any local changes separately,
then fetch and detach the installed checkout at that exact commit before running
its installer. Do not execute an installer from mutable `main`.

```bash
(
  set -euo pipefail
  reviewed_commit=REPLACE_WITH_REVIEWED_40_CHARACTER_COMMIT
  [[ $reviewed_commit =~ ^[0-9a-f]{40}$ ]] || exit 1
  plugin_dir="${XDG_CONFIG_HOME:-$HOME/.config}/omarchy/plugins/user.trackpad-gestures"
  test -z "$(git -C "$plugin_dir" status --porcelain --untracked-files=all)"
  git -C "$plugin_dir" fetch https://github.com/mpweaver/omarchy-trackpad-gestures.git "$reviewed_commit"
  git -C "$plugin_dir" checkout --detach "$reviewed_commit"
  test "$(git -C "$plugin_dir" rev-parse HEAD)" = "$reviewed_commit"
  bash "$plugin_dir/install.sh" --commit "$reviewed_commit"
)
```

## Uninstall

```bash
~/.config/omarchy/plugins/user.trackpad-gestures/uninstall.sh
omarchy plugin remove user.trackpad-gestures --yes
```

Run the cleanup script first so the generated Hyprland configuration is removed before Omarchy deletes the plugin directory.

## Regression tests

Run `python -m unittest discover -s tests -v` with Python 3, Bash, jq, Lua,
and luac installed. Tests use temporary configuration directories and stub
Hyprland/shell commands; they do not modify your desktop configuration.
They cover file permissions, temporary-file symlinks, failure cleanup,
action validation, and screenshot-editor paths containing shell metacharacters.

## License

MIT
