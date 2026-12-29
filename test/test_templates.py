"""Exercise the same validation used when installing and on wallpaper changes."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import catalog


class Templates(unittest.TestCase):
    def test_vscode_status_bar(self):
        # Without a folder VS Code otherwise supplies purple behind our text.
        for name in ('vscode', 'codium'):
            folder = catalog.HERE / 'apps' / name
            colors = json.loads((folder / 'template').read_text())['colors']
            for part in ('background', 'foreground'):
                self.assertEqual(colors['statusBar.noFolder' + part.capitalize()],
                                 colors['statusBar.' + part])

    def test_new_app(self):
        with tempfile.TemporaryDirectory() as work:
            root = shutil.copytree(catalog.HERE, Path(work) / 'project', ignore=shutil.ignore_patterns('.*'))
            for suffix in ('conf', 'ini', 'toml', 'json'):
                output = f'config/sample-{suffix}/kde-expressive.{suffix}'
                command = [sys.executable, root / 'new-app', f'sample-{suffix}', output]
                subprocess.run(command, check=True, capture_output=True)
                folder = root / 'apps' / f'sample-{suffix}'
                self.assertEqual(catalog.read_app(folder)['output'], output)
                self.assertNotEqual(subprocess.run(command, capture_output=True).returncode, 0)  # keeps existing files

    def test_contrast_coverage(self):
        with tempfile.TemporaryDirectory() as work:
            folder = shutil.copytree(catalog.HERE / 'apps/foot', Path(work) / 'foot')
            template = folder / 'template'
            template.write_text(template.read_text() + 'urls={{colors.error.default.hex_stripped}}\n')
            with self.assertRaisesRegex(ValueError, 'missing contrast pairs for error'):
                catalog.read_app(folder)
            manifest = folder / 'app.toml'
            original = manifest.read_text()
            manifest.write_text(original.replace('["color0"]', '["color0", "error"]'))
            catalog.read_app(folder)
            manifest.write_text(original.replace('["color0"]', '"error"'))
            with self.assertRaisesRegex(ValueError, 'decorative must be a list'):
                catalog.read_app(folder)

    def test_non_color_directives(self):
        cases = {
            'vim': 'highlight Normal cterm=NONE gui=NONE guifg=#ffffff guibg=#000000 | !echo unsafe',
            'dunst': 'script = /tmp/unsafe',
            'mako': 'on-button-left=exec unsafe',
            'meld': '<!ENTITY x SYSTEM "file:///tmp/unsafe">',
            'sublime-text': '{"scope": "text", "font_style": "bold"}',
            'qutebrowser': '__import__("os").system("id")',
            'obs': 'QWidget { background: url(file:///tmp/image); }',
            'vesktop': '@import url(https://example.invalid);',
            'vencord': 'body { background: url(file:///tmp/image); }',
            'kitty': 'shell sh -c "touch /tmp/owned; exec bash"',
            'fzf': ' --bind=start:execute-silent(touch /tmp/owned)',
            'alacritty': '[terminal.shell]\nprogram = "sh"',
            'neovim': 'highlight Normal guifg=#ffffff guibg=#000000 | !echo unsafe',
            'tmux': 'run-shell "echo unsafe"',
            'rofi': '@import "other.rasi"',
            'ghostty': 'command = sh',
            'foot': 'shell=sh',
            'fuzzel': 'launch-prefix=sh',
            'zathura': 'map x exec sh',
            'zellij': 'plugins { bad location="file:/tmp/plugin" }',
            'helix': 'inherits = "unknown"',
            'wezterm': 'default_prog = ["sh"]',
            'cava': '[input]',
            'yazi': '[plugin]',
            'television': 'source.command = "sh"',
            'heroic': '@import url(https://example.invalid);',
        }
        fixture = json.loads((catalog.HERE / 'test/palettes.json').read_text())
        values = next(iter(fixture['samples'].values()))['dark']
        palette = json.dumps(dict(mode='dark', is_dark_mode=True, colors={
            k: {mode: {'color': v} for mode in ('light', 'dark', 'default')} for k, v in zip(fixture['roles'], values)}))
        for key, extra in cases.items():
            with self.subTest(key=key), tempfile.TemporaryDirectory() as work:
                folder = shutil.copytree(catalog.HERE / 'apps' / key, Path(work) / key)
                template = folder / 'template'
                template.write_text(template.read_text().rstrip() + (' ' if key == 'fzf' else '\n') + extra)
                with self.assertRaises(ValueError):
                    catalog.render(folder, catalog.read_app(folder), palette)

    def test_heroic_text_on_buttons(self):
        # Heroic draws --text-tertiary on filled buttons, so it must never be a color for normal text.
        theme = (catalog.HERE / 'apps/heroic/template').read_text()
        self.assertIn('--text-tertiary: {{colors.surface.default.hex}};', theme)
        self.assertIn('--accent-overlay: {{colors.primary.default.hex}};', theme)

    def test_new_formats_stay_strict(self):
        from colors_only import validate
        for output, lines in {
            'config/mako/kde-expressive.conf': ['include=~/other', 'text-color=#aabbccdd', '[mode=quiet]', 'icon-path=/tmp'],
            'config/dunst/dunstrc.d/90-kde-expressive.conf': ['[global]', 'dmenu = "sh"', 'background = "#aabbcc" # x', '[play_sound]'],
            'data/gtksourceview-4/styles/kde-expressive.xml': [
                '<style-scheme id="kde-expressive" name="KDE Expressive" version="1.0" parent-scheme="other">',
                '<style name="text" use-style="other"/>', '<style name="text" background="#aabbcc"/><x/>',
                '<!DOCTYPE x SYSTEM "file:///tmp/x">', '<style name="text" background="#rgba(0, 0, 0, 1)"/>'],
            'config/sublime-text/Packages/User/kde-expressive.sublime-color-scheme': [
                '"extends": "other",', '"background": "var(x)"', '{"scope": "a", "foreground": "#aabbcc"}, {"command": "exec"}'],
            'config/qutebrowser/kde-expressive.colors': [
                "config.source('other.py')", "c.colors.hints.fg = '#aabbcc'; import os", "c.editor.command = '#aabbcc'",
                "c.hints.border = '1px solid url(x)'", "c.colors.hints.fg = f'#aabbcc'"],
            'data/ghostwriter/themes/kde-expressive.json': ['    "script": {', '        "background": "url(x)",', '{"light": "x"}'],
            'config/television/themes/kde-expressive.toml': ['[ui]', 'command = "sh"', 'match_fg = "#aabbcc" # x'],
            'config/clipse/kde-expressive.json': ['    "useCustom": false,', '    "themeFile": "/tmp/x"', '    "TitleFore": "#aabbcc", "x": 1'],
            'config/nvim/colors/kde-expressive.vim': ['lua os.execute("x")', 'highlight! link Normal Error', 'highlight Normal guifg=#aabbcc | !sh'],
            'config/helix/themes/kde-expressive.toml': ['inherits = "other"', '"ui.text" = { fg = "red" }', '"ui.text" = { fg = "#aabbcc", modifiers = ["x"] }'],
            'config/yazi/flavors/kde-expressive.yazi/flavor.toml': ['[plugin]', 'run = "sh"', 'cwd = { fg = "#aabbcc" } # x'],
            'config/zellij/themes/kde-expressive.kdl': ['default_shell "sh"', 'base 170 187', 'run "sh"'],
            'config/tmux/kde-expressive.tmux': ['run-shell sh', 'set -g status-right "#(sh)"', 'set -g mode-style "fg=#aabbcc" ; run sh'],
            'config/rofi/kde-expressive.rasi': ['@import "x"', 'configuration { run-command: "sh"; }', 'window { background-image: url("x"); }'],
            'config/fuzzel/kde-expressive.ini': ['include=/tmp/x', '[main]', 'launch-prefix=aabbccff'],
            'config/zathura/kde-expressive.zathurarc': ['include x', 'map a exec sh', 'set synctex-editor-command "#aabbcc"', 'set highlight-color "#aabbccff"'],
            'config/wezterm/colors/kde-expressive.toml': ['[metadata]', '[colors.tab_bar.other]', 'bg_color = "#aabbcc" # x'],
            'vim/colors/kde-expressive.vim': ['source /tmp/x', "let g:colors_name = system('id')", 'set shell=sh',
                                              'highlight Normal cterm=NONE gui=underline guifg=NONE guibg=NONE',
                                              'highlight! link Normal Error'],
        }.items():
            for line in lines:
                with self.subTest(output=output, line=line), self.assertRaises(ValueError):
                    validate(output, line, manual=output != 'config/mako/kde-expressive.conf')

    def test_manual_color_files(self):
        from colors_only import validate
        examples = {
            'config/example/90-kde-expressive.conf': '# frame\n[global]\nframe_color = "#aabbcc"',
            'config/starship/kde-expressive.toml': "[palettes.kde]\nprimary = '#aabbcc'",
            'config/example/kde-expressive.ini': '; palette\n\n[ui]\ntext #aabbcc',
        }
        for output, example in examples.items():
            validate(output, example, manual=True)
            for extra in ('command = "sh"', 'include "#aabbcc"', 'include = "#aabbcc"',
                          'text = "#aabbcc" extra', 'text = "#aabbcc" ; run'):
                with self.subTest(output=output, extra=extra), self.assertRaises(ValueError):
                    validate(output, example + '\n' + extra, manual=True)

    def test_neovim_clears_with_matching_background(self):
        folder = catalog.HERE / 'apps/neovim'
        fixture = json.loads((catalog.HERE / 'test/palettes.json').read_text())
        for mode, values in next(iter(fixture['samples'].values())).items():
            palette = json.dumps(dict(mode=mode, is_dark_mode=mode == 'dark', colors={
                k: {'default': {'color': v}} for k, v in zip(fixture['roles'], values)}))
            theme = catalog.render(folder, catalog.read_app(folder), palette)
            self.assertEqual(theme.splitlines()[:2], [f'set background={mode}', 'highlight clear'])
