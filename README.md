# KDE Expressive Apps

Your wallpaper colors, in more of your apps.

![The Zed editor in the colors of a purple, a green and a blue wallpaper, dark and light](previews/zed.png)

Change your wallpaper and your terminal, editor and other apps change color with it.
You choose which apps. Turning one off brings its old look back.

This is an add-on for [KDE Expressive](https://github.com/AzuredBlue/kde-expressive).

## Install

**You need:** KDE Expressive already set up, Python 3.11 or newer, and
[matugen](https://github.com/InioX/matugen) (tested with 4.2.0).

1. Download this project into a folder you will keep:

   ```sh
   git clone https://github.com/AzuredBlue/kde-expressive-apps.git
   cd kde-expressive-apps
   ```

2. Open the menu:

   ```sh
   ./install.sh
   ```

3. Move with the **arrow keys**, press **Space** to pick apps, then **Enter** to install.

That is all. From now on, the colors follow your wallpaper.

The menu only shows apps it finds on your computer. **Tested** means someone has looked at the theme in the
real app. **Community** means it passes our checks, but needs more testing in the real app.

## Apps

![Heroic, Sublime Text, ghostwriter, Meld, Yazi and Neovim in the colors of one purple wallpaper, each half dark and half light](previews/apps.png)

The picture shows Heroic, Sublime Text, ghostwriter, Meld, Yazi and Neovim with one wallpaper, in dark and light.

Some apps change color right away. Others need a small step.

| App | To see new colors |
|---|---|
| Alacritty, Ghostty, kitty, mako, Neovim, OpenCode, Sublime Text, tmux, Zed, Zellij | Nothing to do |
| VS Code, VSCodium | Nothing to do. If the installer asks, do the [one-time setup](#vs-code-and-vscodium) |
| Kisetsu | Nothing to do while it is running |
| btop, foot, Helix, Heroic, micro, OBS Studio, Prism Launcher, WezTerm, Yazi, Zathura | Reopen the app |
| Dunst | Run `dunstctl reload` |
| qutebrowser | Do the [one-time setup](#qutebrowser), then run `:config-source` |
| Vim | Do the [one-time setup](#vim), then reopen Vim |
| Meld | Do the [one-time setup](#meld), then reopen Meld |
| ghostwriter | Pick **kde-expressive** once under Settings → Theme, then reopen it |
| television | Do the [one-time setup](#television), then open it again |
| Vesktop, Vencord | Turn on KDE Expressive under Vencord → Themes → Local Themes, then reload Discord |
| Clipse, fuzzel, rofi | Open it again |
| tana | Close it, then open it again |
| cava | Press `r`, or reopen it |
| fzf | Log out and back in once. After that, just run it again |
| T3 Code | Pick **KDE Expressive** once in its theme settings |

fish, eza, lazygit and other tools that use your terminal's colors already match once you theme the terminal.

If the menu says **Close first**, close that app and run `./install.sh` again.

## Change your mind

- **Turn an app on or off:** run `./install.sh` again.
- **Remove everything:** run `./uninstall.sh`, then delete the folder.
- **Move the folder:** move it, then run `./install.sh` again.

Your old settings come back when you turn an app off. If you picked another theme in the meantime, that stays.

Before turning off **Kisetsu**, start it. Before turning off **tana**, close it.

## Something not working?

**The installer says a file is missing.** Update KDE Expressive and run its installer. Then try again.

**An app has a dash instead of a checkbox.** Move to it to see why at the bottom of the menu. Usually the app is
open, or you already have a theme file with the same name. We never replace your own files.

**An app was skipped.** We could not change its settings safely. The installer prints the reason and how to
turn the theme on yourself.

**Kisetsu or tana stopped following the wallpaper.** You picked your own color there, so we left it alone.
To follow the wallpaper again, turn the app off in the menu, press Enter, then turn it on the same way.

**See what is on:** run `./kde-expressive-apps list`.

## Notes for some apps

### VS Code and VSCodium

The installer adds the theme to the editor for you. Only do this if the installer asks you to:

1. Open the editor and press `Ctrl+Shift+P`.
2. Type **Install Extension from Location** and press `Enter`.
3. Choose the folder that the installer printed. If you cannot see `.local`, press `Ctrl+H`.
   - VSCodium: `~/.local/share/kde-expressive-apps/codium`
   - VS Code: `~/.local/share/kde-expressive-apps/vscode`
4. Reopen the editor.

If you did these steps with an older version, run `./install.sh` once more. After that, open editors change color too.

If the theme is still listed after you turn it off, remove it from the editor's extensions.

### Vim

Add these two lines to your `vimrc`:

```vim
set termguicolors
colorscheme kde-expressive
```

If your `vimrc` is in `~/.config/vim`, put `set runtimepath^=~/.vim` above them. Remove the lines again if you turn Vim off.

### Meld

Open **Preferences** and choose **KDE Expressive** as the color scheme.

### qutebrowser

1. Open `~/.config/qutebrowser/config.py`. If you do not have that file, create it and make its first line
   `config.load_autoconfig()`, so your current settings stay.
2. Add this line at the end:

   ```python
   config.source('kde-expressive.colors')
   ```

3. Run `:config-source` in qutebrowser.

Remove the line again if you turn qutebrowser off. Web pages keep their own colors.

### Sublime Text

Only the editor changes color. The sidebar keeps the light or dark look of Sublime Text.

### television

1. Open `~/.config/television/config.toml`. If you do not have that file, create it.
2. Under `[ui]`, set the theme. Add the `[ui]` line if it is not there:

   ```toml
   [ui]
   theme = "kde-expressive"
   ```

Put your old theme back if you turn television off.

### Terminals and terminal tools

- **Ghostty, foot, fuzzel:** skipped if you already set your own colors. Comment those out first.
- **WezTerm:** needs an empty config, or one that ends with `return config`.
- **WezTerm, tmux, Neovim, Ghostty:** skipped if you use `~/.wezterm.lua`, `~/.tmux.conf`, `init.vim` or
  `config.ghostty`.
- **tmux:** colors the status bar, borders and messages. Your terminal controls the rest.
- **Zellij:** use a dark terminal in dark mode and a light one in light mode, so its popups stay readable.
- **Clipse, television:** use a dark terminal in dark mode and a light one in light mode, so all text stays readable.
- **Dunst:** only shown if you have your own `~/.config/dunst/dunstrc`. Dunst ignores extra theme files without it.
- **Zathura:** pages only change color if you turned on recoloring in Zathura.
- **fzf:** if it stays the same after you log in again, add this to your bash or zsh settings:

  ```sh
  export FZF_DEFAULT_OPTS_FILE="${XDG_CONFIG_HOME:-$HOME/.config}/fzf/kde-expressive"
  ```

## Your app is not here?

**Add it for everyone:** follow [CONTRIBUTING.md](CONTRIBUTING.md). Most of the time it takes two small text files.

**Use it only on your computer:** make your own [matugen](https://github.com/InioX/matugen) template.

1. Create `~/.config/kde-expressive/config.toml`:

   ```toml
   [config]

   [templates.example]
   input_path = "example.in"
   output_path = "example.txt"
   ```

2. Next to it, create `example.in`:

   ```text
   accent={{colors.primary.default.hex}}
   ```

3. Run `./kde-expressive-apps sync`. Your colors are now in `example.txt`.

It updates with your wallpaper from then on. Only use matugen configs you trust, because they can run commands.

## How it works

KDE Expressive saves your wallpaper colors in `~/.local/share/kde-expressive/colors.json`. A small systemd
service notices when that file changes and updates the apps you picked. It remembers what it changed in
`~/.local/share/kde-expressive-apps/choices`, so do not delete that folder before you uninstall.

## License

BSD-2-Clause. The btop, Prism Launcher, Heroic, ghostwriter, television and Clipse templates are based on
[InioX/matugen-themes](https://github.com/InioX/matugen-themes) ([MIT license](LICENSE.matugen-themes)).
