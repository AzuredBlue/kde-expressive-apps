# Add an app

You need two small text files. Most apps need no programming.

This guide adds Dunst, a notification app, as an example. Replace `dunst` with your app.

## 1. Get the project

Fork this project on GitHub, then download your fork:

```sh
git clone https://github.com/YOUR-NAME/kde-expressive-apps.git
cd kde-expressive-apps
```

## 2. Create the two files

Give the name of your app and the place where its theme file goes:

```sh
./new-app dunst config/dunst/dunstrc.d/90-kde-expressive.conf
```

`config/` means `~/.config/` and `data/` means `~/.local/share/`. Put `kde-expressive` in the file name.

You now have `apps/dunst/template` and `apps/dunst/app.toml`, already filled in. The next two steps make them fit your app.

## 3. Choose the colors: `apps/dunst/template`

Copy the color part of a theme that works in your app. Then replace each color with a wallpaper color:

```ini
[urgency_normal]
background = "{{colors.surface.default.hex}}"
foreground = "{{colors.on_surface.default.hex}}"
```

These are the most useful colors:

| Use it for | Color | Text on top of it |
|---|---|---|
| Window background | `surface` | `on_surface` |
| Panels and popups | `surface_container` | `on_surface` |
| Accent, buttons | `primary` | `on_primary` |
| Selected items | `secondary_container` | `on_secondary_container` |
| Less important text | `on_surface_variant` | |
| Errors | `error` | `on_error` |
| Terminal colors | `color0` to `color15` | |

`default` follows light and dark mode for you.

## 4. Describe the app: `apps/dunst/app.toml`

Most of this is already right. Check each line, above all `reload`, `manual` and `contrast`:

```toml
name = "Dunst"
status = "community"
maintainer = "your GitHub name"
detect = ["dunst", "config/dunst"]
output = "config/dunst/dunstrc.d/90-kde-expressive.conf"
format = "text"
reload = "Restart Dunst"
manual = "Restart Dunst."
activation = "manual"
contrast = [["on_surface", "surface"]]
```

| Line | What to write |
|---|---|
| `detect` | How to find the app: its command, or its settings folder. One match is enough |
| `output` | Where the theme file goes. `config/` means `~/.config/` and `data/` means `~/.local/share/`. Put `kde-expressive` in the file name |
| `format` | `json` or `toml` for those files. `text` for everything else |
| `reload` | What makes new colors appear, such as `Automatic` or `Reopen` |
| `manual` | One short step to turn the theme on by hand |
| `activation` | `manual` if people turn the theme on themselves. To do it for them, see [below](#turn-the-theme-on-automatically) |
| `contrast` | Every text color with the background behind it. Include muted text, errors and selections. For colors used only for decoration, add a separate line like `decorative = ["outline"]` |

## 5. Check it

Install [matugen](https://github.com/InioX/matugen), then run:

```sh
./check
```

It tries light and dark mode with several wallpapers. It does not touch your own settings.

- **Your app shows a number and the end says `OK`:** it passed.
- **It says `missing contrast pairs for error`**. Add `["error", "surface"]` to `contrast` if errors appear on `surface`.
- **It says something like `3.20:1`:** that text is too hard to read. Pick another color. You need at least 4.5.
- **It says `expected only supported color declarations`:** see [What can go in a template](#what-can-go-in-a-template).

## 6. Try it in the real app

Use a test account or a spare profile if you can.

1. Run `./install.sh` and turn your app on.
2. Change the wallpaper. Do the colors change?
3. Switch between light and dark. Can you read everything, including selected text and errors?
4. Turn your app off. Does the old look come back?

## 7. Send it

Commit your two files, push them to your fork and open a pull request. GitHub shows a short form. It asks for:

- one light and one dark screenshot, with the same wallpaper
- the version of the app you used

New apps start as `community`. They become `tested` after a reviewer has looked at the theme in the real app.

---

## What can go in a template

Only colors. No commands, scripts or links, because these files end up on other people's computers.

| File type | What works |
|---|---|
| `.conf`, `.ini`, `.toml` with `activation = "manual"` | Sections, comments, and one color per line, such as `frame = "#aabbcc"` |
| `.json` | A normal JSON theme |
| Anything else | Needs a small change to our code. Open an issue and we will help |

To use a different color in light mode, write:

```text
<* if {{is_dark_mode}} *>{{colors.surface_container.default.hex}}<* else *>{{colors.surface.default.hex}}<* endif *>
```

## Turn the theme on automatically

If one setting in the app picks the theme, we can change it for people and put it back later.
Use `activation = "settings"` and add this to the end of `app.toml`:

```toml
[[settings]]
method = "json"
file = "config/zed/settings.json"
key = "theme"
value = "KDE Expressive"
```

This works for these kinds of settings:

| The setting looks like | `method` | Example to copy |
|---|---|---|
| `"theme": "name"` in a JSON settings file | `json` | `apps/zed` |
| `color_theme = name` in a `.conf` file | `ini` | `apps/btop` |
| `include kde-expressive.conf` | `include` | `apps/kitty` |

If the app saves its settings when it closes, add `close = ["process-name"]`. People are then asked to close it first.

Does your app need something else? Use `activation = "manual"` for now and open an issue.

---

## For reviewers

`./check` cannot know what every app does with a file. Before merging, also check that:

1. The folder has only `app.toml` and `template`, and neither is executable.
2. The files and settings really belong to that app, and the setting only picks a theme.
3. The finished theme has no commands, includes, links or extension code, in light and dark.
4. `contrast` lists the real text and background pairs, including muted and selected text.
5. The instructions shown to people are safe.

Changes to the Python files need their own review:

- `presets.py` holds the fixed line that turns a theme on in apps such as Neovim and tmux.
- `colors_only.py` lists exactly which lines a theme may contain. Keep it strict.
- Each new format needs a harmful example in `test/test_templates.py` that must be rejected.
