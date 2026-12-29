"""Exercise the same validation used when installing and on wallpaper changes."""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import catalog


class Templates(unittest.TestCase):
    def test_non_color_directives(self):
        cases = {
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
            'heroic': '@import url(https://example.invalid);',
        }
        fixture = json.loads((catalog.HERE / 'test/palettes.json').read_text())
        values = next(iter(fixture['samples'].values()))['dark']
        palette = json.dumps(dict(is_dark_mode=True, colors={
            k: {'default': {'color': v}} for k, v in zip(fixture['roles'], values)}))
        for key, extra in cases.items():
            with self.subTest(key=key), tempfile.TemporaryDirectory() as work:
                folder = shutil.copytree(catalog.HERE / 'apps' / key, Path(work) / key)
                template = folder / 'template'
                template.write_text(template.read_text().rstrip() + (' ' if key == 'fzf' else '\n') + extra)
                with self.assertRaises(ValueError):
                    catalog.render(folder, catalog.read_app(folder), palette)
