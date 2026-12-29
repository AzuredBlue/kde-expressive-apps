"""Reviewed single-line theme selectors. App metadata cannot supply shell or editor code."""
import re
import tomllib

# Settings file, theme file, literal selector, optional existing setting pattern.
PRESETS = {
    'yazi': ('yazi/theme.toml', 'yazi/flavors/kde-expressive.yazi/flavor.toml', '', None),
    'wezterm': ('wezterm/wezterm.lua', 'wezterm/colors/kde-expressive.toml', 'config.color_scheme = "kde-expressive"', r'config\.color_scheme[ \t]*=[ \t]*"[^"]*"'),
    'ghostty': ('ghostty/config', 'ghostty/themes/kde-expressive', 'theme = kde-expressive', r'theme[ \t]*=[ \t]*[^#\r\n]*?'),
    'foot': ('foot/foot.ini', 'foot/kde-expressive.ini', 'include={output}', None),
    'fuzzel': ('fuzzel/fuzzel.ini', 'fuzzel/kde-expressive.ini', 'include={output}', None),
    'neovim': ('nvim/init.lua', 'nvim/colors/kde-expressive.vim', 'vim.cmd.colorscheme("kde-expressive")', None),
    'helix': ('helix/config.toml', 'helix/themes/kde-expressive.toml', 'theme = "kde-expressive"', r'theme\s*=\s*["\'][^"\']*["\']'),
    'tmux': ('tmux/tmux.conf', 'tmux/kde-expressive.tmux', 'source-file "{output}"', None),
    'zellij': ('zellij/config.kdl', 'zellij/themes/kde-expressive.kdl', 'theme "kde-expressive"', r'theme[ \t]+"[^"]*"'),
    'cava': ('cava/config', 'cava/themes/kde-expressive', "theme = 'kde-expressive'", None),
    'zathura': ('zathura/zathurarc', 'zathura/kde-expressive.zathurarc', 'include kde-expressive.zathurarc', None),
    'rofi': ('rofi/config.rasi', 'rofi/kde-expressive.rasi', '@import "kde-expressive.rasi"', None),
}


def check_overrides(text, key):
    """Do not promise a complete theme when the main config also defines colors."""
    if key not in ('ghostty', 'foot', 'fuzzel', 'cava'):
        return
    section = ''
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith('['):
            section = line.partition(']')[0][1:].strip().lower()
        name, sep, _ = line.partition('=')
        name = name.strip().lower()
        if not sep or line.startswith(('#', ';')):
            continue
        if key == 'ghostty':
            conflict = name in ('background', 'foreground', 'cursor-color', 'palette',
                                'selection-foreground', 'selection-background')
        elif key == 'cava':
            conflict = section == 'color' and (name in ('background', 'foreground', 'gradient',
                       'horizontal_gradient') or name.startswith(('gradient_color_', 'horizontal_gradient_color_')))
        else:
            conflict = section in ('colors', 'colors-light', 'colors-dark')
        if conflict:
            raise ValueError(f'comment out the explicit {name} setting in {key} before enabling the theme')


def edit_preset(text, key, output, undo):
    _, _, line, pattern = PRESETS[key]
    if '{output}' in line and not re.fullmatch(r'[ /\w.+@-]+', output):
        raise ValueError('unsupported include path')
    line = line.replace('{output}', output)
    nl = '\r\n' if '\r\n' in text else '\n'
    if key == 'neovim' and undo is None and re.search(r'(?m)^return\b', text):
        raise ValueError('cannot append after a Lua return')
    if key == 'helix':
        tomllib.loads(text)
    pos = len(text)
    if key == 'wezterm':
        if not text.strip() or undo and undo.get('standalone'):
            line = 'return { color_scheme = "kde-expressive" }'
            if undo is None:
                return text + line + nl, dict(standalone=True)
            return text.removesuffix(line + nl), None
        end = re.search(r'(?m)^return config[ \t]*\r?$', text)
        if not end and undo is not None:
            return text, None
        if not end:
            raise ValueError('unsupported WezTerm config, expected return config')
        pos = end.start()
    if key in ('foot', 'fuzzel', 'helix'):
        section = re.search(r'(?m)^[ \t]*\[', text)
        if section:
            pos = section.start()
    matches = list(re.finditer(r'(?m)^[ \t]*(' + (pattern or re.escape(line)) +
                               r')(?=[ \t]*(?:#.*|//.*|--.*)?\r?$)', text[:pos]))
    if len(matches) > 1:
        raise ValueError('ambiguous theme selector')
    if matches:
        m = matches[0]
        if undo is None:
            return text[:m.start(1)] + line + text[m.end(1):], dict(old=m[1])
        if m[1] != line:
            return text, None
        if 'old' in undo:
            return text[:m.start(1)] + undo['old'] + text[m.end(1):], None
        start = m.start(1) - len(undo['prefix'])
        added = undo['prefix'] + line + nl
        if start >= 0 and text.startswith(added, start):
            return text[:start] + text[start+len(added):], None
    if undo is not None:
        return text, None
    prefix = nl if pos and text[pos-1] != '\n' else ''
    result = text[:pos] + prefix + line + nl + text[pos:]
    if key == 'helix':
        tomllib.loads(result)
    return result, dict(prefix=prefix)
