# KDE Expressive Apps

Give other apps the colors of your KDE wallpaper. Each app is optional and starts off.

## Install

First install [KDE Expressive](https://github.com/AzuredBlue/kde-expressive) and make sure it has written
`~/.local/share/kde-expressive/matugen.json`. This companion uses Python 3.11 or newer,
matugen (tested with 4.2.0) and your systemd user session.

Keep this folder where it can stay and run `./install.sh`. Use the arrows to move, Space to choose apps,
and Enter to install. Esc cancels. Run the installer again to change your choices or after moving the folder.

The menu shows apps found by command or profile folder. **Tested** means the theme has been viewed
in a running app. **Community** means it has passed the automated checks and is awaiting that review.
A dash marks an unavailable choice. An existing theme file we didn't create stays yours.

| Apps | When the colors change |
|---|---|
| Zed, kitty, Alacritty, Zellij | Automatically |
| Ghostty, WezTerm, foot, Neovim, Helix, Yazi, Zathura | Reopen the app |
| rofi, fuzzel | Next launch |
| tmux | Next server start, or source the generated file in the existing server |
| cava | Press `c` or reopen |
| btop, Prism Launcher, micro, OpenCode, Heroic | Reopen the app |
| VS Code and VSCodium | Register once as described below, then reload the window or reopen |
| fzf | Log out and back in once, then run fzf again |
| Kisetsu | While running, via its settings API |
| tana | After closing, at next launch |
| T3 Code | Select KDE Expressive once in theme settings. Live reload is unverified |

Close apps marked **Close first** before turning them on or off. If a settings file is ambiguous or cannot
be edited safely, the installer skips the app and prints the manual step.

- **VS Code and VSCodium** need one approval in the editor. Run **Developer: Install Extension from Location**
  in the command palette and select the folder containing the printed `package.json`.
  The installer sets the color theme in your default profile. It leaves extension registration to the editor.
  Remove the local extension in the editor if it still appears after uninstalling.
- **fzf** uses a private `environment.d` file. For shells that don't inherit the systemd user environment,
  run `export FZF_DEFAULT_OPTS_FILE="${XDG_CONFIG_HOME:-$HOME/.config}/fzf/kde-expressive"`.
  An existing custom environment variable is left alone.
- **Kisetsu and tana** are community adapters tested with a fake API and temporary profiles.
  Kisetsu reads and posts settings at `127.0.0.1:8085/api/settings`. tana updates the theme seed
  in `user.json` and the existing boot cache. Only pending colors start a user service.
  It waits for tana to exit or retries Kisetsu every five minutes and resumes after login. Choosing your own accent pauses tracking. Turn the option off and
  back on to follow the wallpaper again. For removal, start Kisetsu and close tana first.
- **Ghostty, foot, fuzzel and cava** skip activation if the main config already defines
  conflicting colors. Comment out those settings first if you want the wallpaper palette.
- **Zellij** uses the terminal background for some overlays. Use a matching light or dark terminal
  to keep them readable. **tmux** styles the status bar, borders and prompts. Your terminal controls
  shell colors. **Zathura** changes document colors only when you have enabled recoloring.
- **WezTerm** supports a new config or one ending in `return config`. The installer skips legacy
  `~/.wezterm.lua`, `~/.tmux.conf`, Neovim's `init.vim` and Ghostty's alternative `config.ghostty`
  to avoid adding a competing config. **Yazi** selects the same flavor in light and dark modes.
- **Heroic** is community support. Only the changelog was visible during visual testing.
- Obsidian needs a vault-specific destination and selection. Telegram requires importing a theme
  into a signed-in profile. Neither is included.
- Discord mods are omitted because the chat interface could not be verified without signing in.
  bat requires a compiled syntax and theme cache. A separate theme file alone did not work.

## Updates and removal

The installer sets the relevant theme key or include once. A systemd user path unit watches KDE Expressive's
palette. On each change, `./kde-expressive-apps sync` updates selected themes and any enabled accent settings.
Use `./kde-expressive-apps list` to see choices and conflicts.

Turn a choice off or run `./uninstall.sh` to restore the previous setting. If you have picked another
theme or edited a generated file, your changes stay. The installer records just the affected settings and
file hashes under `~/.local/share/kde-expressive-apps/choices`. Keep that folder until removal finishes.
After an interruption, repeat the installer or uninstaller to finish. XDG config and data locations are respected.

## Your own templates

For untested apps, use a standard matugen config at `~/.config/kde-expressive/config.toml`.
These files and their outputs are yours to manage. Only use configs you trust, as matugen can run hooks.

```toml
[config]

[templates.example]
input_path = "example.in"
output_path = "example.txt"
```

Put `accent={{colors.primary.default.hex}}` in `example.in` next to that config. Run
`./kde-expressive-apps sync` to try it. Material roles have `default`, `light` and `dark` values.
Use `{{colors.color0.default.hex}}` through `{{colors.color15.default.hex}}` for the terminal palette.
Base16, tonal palettes and custom colors such as red, yellow and purple are not provided.

## Contribute

See [CONTRIBUTING.md](CONTRIBUTING.md) to add an app. Run `./check` before submitting a change.

BSD-2-Clause. The btop, Prism Launcher and Heroic templates adapt
[InioX/matugen-themes](https://github.com/InioX/matugen-themes) under its
[MIT license](LICENSE.matugen-themes).
