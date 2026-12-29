# Add an app

1. Copy `apps/zed` to `apps/my-app`. Keep just two regular, non-executable files,
   `app.toml` and `template`. No central list needs editing.
2. Set the name, your maintainer handle and `status = "community"`. In `detect`, list command names
   or profile directories such as `config/my-app`. One match is enough. Use `close` for process names
   if the app saves settings on exit. Give the observed reload behavior and a short manual activation step.
3. Choose a separate theme under `config/` or `data/`, relative to the corresponding XDG root.
   Set `format` to `json`, `toml` or `text`. Use matugen color expressions in `template`.
   Copy the mode conditional in the VS Code example if needed. No scripts, hooks or commands.
4. For `activation = "settings"`, give one `[[settings]]` per file. Use `json` for one literal key,
   `nested` for a two-level JSON path, `ini` for a key or section.key, `include` for an include line,
   or `toml` for general.import. See Heroic for `{folder}`. Use `activation = "manual"` without settings
   if no safe method exists. New activation or reload methods belong in a separate shared-code review.
5. List foreground and background role pairs in `contrast`, including muted text and selections.
   Run `./check`. It renders all apps in both modes with four KDE Expressive palettes in a temporary home,
   checks syntax and a minimum 4.5:1 ratio, and tests reversible settings edits.
6. In a disposable profile, test installation, a wallpaper change while open, and removal after picking
   another theme. Attach light and dark screenshots from the same wallpaper and note the app version.
   Reviewers check the rendered files for app-specific behavior before marking a theme tested.

Review the actual setting and destination in the app's documentation. Check that the selected file belongs
to that app, that detection and process guards match it, and that the setting selects only a theme.
Inspect both rendered modes for commands, includes, network access, external resources, executable
extension fields and misleading contrast pairs. Check that the displayed instructions are safe.
The automated checks limit formats, color declarations and setting keys. They cannot establish what an
arbitrary app will do with a file. Changes to those limits need a separate shared-code review.

For apps that load themes as commands, `preset` selects a fixed directive from `presets.py`.
The app ID, settings file and theme path must match. Review new selectors and full-line patterns
in `colors_only.py` separately. Reject extra commands, separators, imports and arbitrary options.
Add a hostile example to `test/test_templates.py` for each new format.

## When a folder is enough

Use `activation = "manual"` and give the user one selection step for standalone JSON themes
or plain color files ending in `.conf`, `.ini` or `.toml`. No Python changes are needed.
Plain files accept blank lines, whole-line comments, sections such as `[palettes.kde]`, and
one six-digit hex color per key, such as `frame_color = "#aabbcc"` or `foreground #aabbcc`.
TOML must also parse as TOML. Bundled app formats keep their own restrictions.

Reuse an existing settings method only for supported theme keys. A new automatic selector,
executable format, or syntax beyond plain colors needs a separately reviewed preset or validator.
