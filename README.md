# Omarchy Trackpad Gestures

A Quickshell bar widget for configuring Hyprland trackpad gestures on Omarchy.

![Trackpad Gestures configuration panel](assets/trackpad-gestures-preview.png)

The popup configures 2-, 3-, and 4-finger swipes and pinches, toggles all gestures, changes click/tap mappings, and assigns a trackpad click to screenshots or screen recording. Changes persist in `~/.config/omarchy/shell.json` and apply live through a generated `~/.config/hypr/gestures-generated.lua` file.

## Requirements

- Omarchy 4 or newer
- Hyprland 0.55 or newer with Lua configuration
- `git` and `jq`

## Install

Run this block in a terminal. It downloads the single installer to a unique
temporary file, runs it only after the download succeeds, and cleans up afterward:

```bash
(
  set -e
  installer=$(mktemp)
  trap 'rm -f -- "$installer"' EXIT
  curl -fsSL https://raw.githubusercontent.com/mpweaver/omarchy-trackpad-gestures/main/install.sh -o "$installer"
  bash "$installer"
)
```

The installer downloads and registers the plugin through `omarchy plugin add`
if it is missing, then backs up `input.lua` and `shell.json`, adds the widget
to the right side of the bar, and reloads Hyprland. No separate plugin-add
command is needed. The download block requires `curl`.

If you already have the checkout, you can run `bash install.sh` directly.
Repeated runs preserve the checkout and do not duplicate the widget or loader.
Use the update commands below to download newer plugin code.

Automatic download uses Omarchy's standard `~/.config` location. For a custom
`XDG_CONFIG_HOME`, place the checkout at
`$XDG_CONFIG_HOME/omarchy/plugins/user.trackpad-gestures` first, then run its
`install.sh`; the configuration and helper paths honor that location.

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

```bash
omarchy plugin update user.trackpad-gestures --yes
~/.config/omarchy/plugins/user.trackpad-gestures/install.sh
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
