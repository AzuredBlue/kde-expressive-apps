"""Reviewed single-line theme selectors. App metadata cannot supply shell or editor code."""
import re
import tomllib

# Settings file, theme file, literal selector, optional existing setting pattern.
PRESETS = {
    'yazi': ('yazi/theme.toml', 'yazi/flavors/kde-expressive.yazi/flavor.toml', '', None),
    'wezterm': ('wezterm/wezterm.lua', 'wezterm/colors/kde-expressive.toml', 'config.color_scheme = "kde-expressive"', r'config\.color_scheme[ \t]*=[ \t]*"[^"]*"'),
    'ghostty': ('ghostty/config', 'ghostty/themes/kde-expressive', 'theme = kde-expressive', r'theme[ \t]*=[ \t]*[^#\r\n]*?'),
    'mako': ('mako/config', 'mako/kde-expressive.conf', 'include={output}', None),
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


WEZTERM_WATCH = ('require("wezterm").add_to_config_reload_watch_list('
                 'require("wezterm").config_dir .. "/colors/kde-expressive.toml")')


def edit_preset(text, key, output, undo):
    if key != 'wezterm':
        return selector(text, key, output, undo)
    # Watch the generated file itself, including when a new one replaces it.
    nl = '\r\n' if '\r\n' in text else '\n'
    if undo is not None:
        if undo.get('watch'):
            text = text.replace(WEZTERM_WATCH + nl, '', 1)
        return selector(text, key, output, undo)
    new, record = selector(text, key, output, undo)
    if WEZTERM_WATCH not in new:
        pos = len(text) if record.get('standalone') else re.search(r'(?m)^return config[ \t]*\r?$', new).start()
        new = new[:pos] + WEZTERM_WATCH + nl + new[pos:]
        record['watch'] = True
    return new, record


def selector(text, key, output, undo):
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
    if key in ('foot', 'fuzzel', 'helix', 'mako'):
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
