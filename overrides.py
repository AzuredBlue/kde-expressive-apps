"""Find settings of the user that would hide a theme. They are only reported, never changed."""
import re
import tomllib
from pathlib import Path

from settings import json_object

INCLUDES = {'foot': 'include', 'ghostty': 'config-file'}


class Hidden(ValueError):
    def __init__(self, file, fix):
        super().__init__(f'your own settings would hide this theme. In {file}, {fix}. Then rerun install.sh')


def check_colors(app, file, text, seen=()):
    """foot, fuzzel and Ghostty. Included foot and Ghostty files can win over the theme too."""
    section = ''
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if line.startswith('['):
            section = line.partition(']')[0][1:].strip().lower()
        name, sep, value = line.partition('=')
        name = name.strip().lower()
        if not sep or line.startswith(('#', ';')):
            continue
        if name == INCLUDES.get(app):
            target = value.strip().removeprefix('?').strip('"')
            target = Path.home() / target[2:] if target.startswith('~/') else file.parent / target
            if target.is_file() and target not in (file, *seen):
                check_colors(app, target, target.read_text(errors='replace'), (file, *seen))
        elif app == 'ghostty':
            if (name in ('background', 'foreground', 'cursor-color', 'palette',
                         'selection-foreground', 'selection-background') or name == 'theme' and seen):
                raise Hidden(file, f'comment out {name} (line {number})')
        elif section in ('colors', 'colors-light', 'colors-dark'):
            raise Hidden(file, f'comment out {name} (line {number})')


def check_overrides(app, file, text):
    if app in ('foot', 'fuzzel', 'ghostty'):
        check_colors(app, file, text)
    elif app == 'alacritty':
        colors = tomllib.loads(text).get('colors', {})
        own = [f'colors.{key}' for key in ('primary', 'cursor', 'selection', 'normal', 'bright') if colors.get(key)]
        if own:
            raise Hidden(file, f"comment out {', '.join(own)}")
    elif app == 'helix':
        if isinstance(tomllib.loads(text).get('theme'), dict):
            raise Hidden(file, 'comment out the theme setting with a dark and a light theme')
    elif app == 'kitty':
        for name in ('dark-theme', 'light-theme', 'no-preference-theme'):
            if (file.parent / f'{name}.auto.conf').exists():
                raise Hidden(file.parent, f'rename {name}.auto.conf')
    elif app == 'wezterm':
        code = re.sub(r'--\[\[.*?\]\]', lambda m: '\n' * m[0].count('\n'), text, flags=re.S)
        if match := re.search(r'(?m)^[ \t]*config\.colors\b', code):
            raise Hidden(file, f"comment out config.colors (line {code.count(chr(10), 0, match.start()) + 1})")
    elif app == 'zellij':
        if all(re.search(rf'(?m)^[ \t]*theme_{mode}\b', text) for mode in ('dark', 'light')):
            raise Hidden(file, 'comment out theme_dark and theme_light')
    elif app in ('codium', 'vscode'):
        key = 'window.autoDetectColorScheme'
        if json_object(text if text.strip() else '{}', [key])[3] is True:
            raise Hidden(file, f'set {key} to false')
