# KDE Expressive Apps

Recolors Zed, kitty, VS Code, OBS Studio and 34 other apps to match your Plasma wallpaper.
It needs [KDE Expressive](https://github.com/AzuredBlue/kde-expressive), which picks the colors.

![Heroic, Sublime Text, ghostwriter, Meld, Yazi and Neovim with one purple wallpaper, each half dark and half light](previews/apps.png)

## Install

You need KDE Expressive, Python 3.11 or newer and [matugen](https://github.com/InioX/matugen) (tested with 4.2.0).

```sh
git clone https://github.com/AzuredBlue/kde-expressive-apps.git
cd kde-expressive-apps
./install.sh
```

Pick apps with the arrow keys and Space, then press Enter. The menu lists the supported apps it finds on your computer.
Keep the folder, because the themes are updated from it.

**Tested** apps were checked by eye in dark and light. **Community** apps only passed the automatic contrast check.

## Apps

When the wallpaper changes:

| App | What you do |
|---|---|
| Alacritty, Ghostty, kitty, mako, Neovim, OpenCode, Sublime Text, tmux, VS Code, VSCodium, WezTerm, Zathura, Zed, Zellij | Nothing |
| Kisetsu | Nothing, if it is running |
| btop, Clipse, foot, Helix, Heroic, micro, OBS Studio, Prism Launcher, tana, Yazi | Reopen it |
| fuzzel, rofi | Nothing. The next menu uses the new colors. |
| cava | Press `r` |
| Dunst | Run `dunstctl reload` |
| fzf | Nothing, after you log out and in once |

These need setting up once:

| App | Setup | When the wallpaper changes |
|---|---|---|
| ghostwriter | Settings → Theme → **kde-expressive** | Reopen it |
| Meld | Preferences → color scheme **KDE Expressive** | Reopen it |
| qutebrowser | [Add a line to `config.py`](#qutebrowser) | Run `:config-source` |
| T3 Code | Pick **KDE Expressive** in the theme settings | Nothing |
| television | In `~/.config/television/config.toml`, set `theme = "kde-expressive"` under `[ui]` | Reopen it |
| Vesktop, Vencord | Vencord → Themes → Local Themes → **KDE Expressive** | Reload Discord |
| Vim | [Add two lines to `vimrc`](#vim) | Reopen it |

fish, eza and lazygit use the terminal's colors, so theme the terminal instead.

## Change or remove

- Turn apps on or off: `./install.sh`
- Remove everything: `./uninstall.sh`, then delete the folder
- Move the folder: move it, then run `./install.sh`

Turning an app off puts its old theme back, unless you have picked another one since.
If you set an app up by hand, undo that by hand too.

Start Kisetsu before you turn it off. Close tana before you turn it off.

## Problems

**The installer says a file is missing, or to update KDE Expressive.** Update KDE Expressive, run its `install.sh`, then try again.

**An app has a dash instead of a checkbox.** Select it and read the bottom line of the menu. Either the app is open,
or you have your own theme file with the same name, which is never overwritten.

**An app was skipped.** Its settings could not be edited safely. The installer prints why and how to do it by hand.

**Kisetsu or tana stopped changing.** You picked a color in the app, so it was left alone. Turn the app off and on again in the menu.

## Notes

### VS Code and VSCodium

The installer adds the theme. If it can't, it asks you to do this:

1. Press `Ctrl+Shift+P` and run **Developer: Install Extension from Location**.
2. Choose `~/.local/share/kde-expressive-apps/codium`, or `vscode` for VS Code. `Ctrl+H` shows hidden folders.
3. Reopen the editor.

### OpenCode

Needs version 2. If the installer asks, pick any theme once with `/themes`, then run `./install.sh` again.

### Vim

```vim
set termguicolors
colorscheme kde-expressive
```

If your `vimrc` is in `~/.config/vim`, put `set runtimepath^=~/.vim` above these lines.

### qutebrowser

Add this to the end of `~/.config/qutebrowser/config.py`:

```python
config.source('kde-expressive.colors')
```

If the file is new, make `config.load_autoconfig()` its first line, or qutebrowser ignores the settings you made in the app.

### Others

- **Ghostty, foot, fuzzel:** skipped if you set your own colors. Comment those out first.
- **Ghostty, Neovim, tmux, WezTerm:** skipped if you use `config.ghostty`, `init.vim`, `~/.tmux.conf` or `~/.wezterm.lua`.
- **WezTerm:** the config must be empty or end with `return config`. Leave automatic config reload on. If already installed, turn WezTerm off and back on in the installer once to add the color file watcher.
- **Clipse, television, Zellij:** use a dark terminal in dark mode and a light one in light mode, or some text is hard to read.
- **Dunst:** only listed if you have a `~/.config/dunst/dunstrc`.
- **Sublime Text:** the sidebar keeps its own colors.
- **Zathura:** needs the D-Bus `ExecuteCommand` method for live changes. Pages change color only with recoloring on.
- **fzf:** if nothing changes after logging in again, add this to your bash or zsh settings:

  ```sh
  export FZF_DEFAULT_OPTS_FILE="${XDG_CONFIG_HOME:-$HOME/.config}/fzf/kde-expressive"
  ```

## Add an app

[CONTRIBUTING.md](CONTRIBUTING.md) shows how. Most apps take two small text files.

To theme something only for yourself, put matugen templates in `~/.config/kde-expressive/config.toml`:

```toml
[config]

[templates.example]
input_path = "example.in"
output_path = "example.txt"
```

A template is any text with colors in it, like `accent={{colors.primary.default.hex}}`.
Run `./kde-expressive-apps sync` to try it. Matugen configs can run commands, so only use ones you trust.

## How it works

KDE Expressive writes `~/.local/share/kde-expressive/colors.json`. A systemd user service watches that file and updates
the apps you picked. The old settings are kept in `~/.local/share/kde-expressive-apps/choices`, so don't delete that folder.

## License

BSD-2-Clause. The btop, Clipse, ghostwriter, Heroic, Prism Launcher and television templates are based on
[InioX/matugen-themes](https://github.com/InioX/matugen-themes) ([MIT](LICENSE.matugen-themes)).
