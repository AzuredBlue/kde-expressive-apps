"""Read app descriptions and render them without any app-supplied commands or hooks."""
import json
import os
import re
import shutil
import subprocess
import tempfile
import tomllib

import colors_only
from live import EDITORS
from presets import PRESETS
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONFIG = Path(os.getenv("XDG_CONFIG_HOME") or Path.home() / ".config")
DATA = Path(os.getenv("XDG_DATA_HOME") or Path.home() / ".local/share")
STATE = DATA / "kde-expressive-apps"
PALETTE = DATA / "kde-expressive/colors.json"
CUSTOM = CONFIG / "kde-expressive/config.toml"
ROOTS = {"config": CONFIG, "data": DATA}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def path(name, settings=False):
    root, _, rest = name.partition('/')
    if name in ('vim/colors', 'vim/colors/kde-expressive.vim'):
        base = Path.home() / '.vim'
        target = base / rest
        require(target.resolve().is_relative_to(base.resolve()), 'Vim colors path escapes ~/.vim')
        return target
    if name in ('t3/themes', 't3/themes/kde-expressive.json'):
        return Path.home() / '.t3/userdata' / rest
    require(root in ROOTS and re.fullmatch(r'[\w. +@/-]+', rest) and
            not {'', '.', '..'}.intersection(rest.split('/')), f"unsafe path: {name}")
    base = ROOTS[root]
    target = base / rest
    if not settings:
        require(target.resolve().is_relative_to(base.resolve()), f"path escapes {base}: {name}")
    return target


def read_app(folder):
    require(re.fullmatch('[a-z0-9][a-z0-9-]*', folder.name) and not folder.is_symlink(), "invalid folder")
    files = list(folder.iterdir())
    require({p.name for p in files} == {'app.toml', 'template'} and
            all(p.is_file() and not p.is_symlink() and not p.stat().st_mode & 0o111 for p in files),
            "expected only app.toml and template as regular data files")
    app = tomllib.loads((folder / 'app.toml').read_text())
    fields = {'name', 'status', 'maintainer', 'detect', 'output', 'format', 'reload', 'manual', 'contrast', 'activation'}
    require(set(app) - {'close', 'settings', 'register', 'decorative'} == fields, "missing or unknown fields")
    for field in fields - {'detect', 'contrast'}:
        value = app[field]
        require(isinstance(value, str) and value.strip() and value.isprintable(), f"invalid {field}")
    require(app['status'] in ('tested', 'community') and app['format'] in ('text', 'toml', 'json'), "invalid status or format")
    require(app['activation'] in ('settings', 'manual', 'accent') and
            (app['activation'] == 'settings') == bool(app.get('settings')), "invalid activation")
    if app['activation'] == 'accent':
        require(folder.name in ('kisetsu', 'tana') and
                app['output'] == f'data/kde-expressive-apps/{folder.name}/kde-expressive.json',
                'unsupported accent adapter')
    require(isinstance(app.get('register', False), bool) and
            (folder.name in EDITORS or not app.get('register')), "invalid registration flag")
    for group in ('close', 'detect'):
        require(isinstance(app.get(group, []), list) and app['detect'], "expected detection lists")
        for item in app.get(group, []):
            if group == 'detect' and '/' in item:
                path(item)
            else:
                require(re.fullmatch(r'[\w.:-]+', item), "expected a program name")
    output = path(app['output'])
    require(len(Path(app['output']).parts) >= 3 and
            Path(app['output']).parts[1] not in ('systemd', 'environment.d', 'autostart', 'applications', 'kde-expressive')
            and output.suffix not in ('.desktop', '.sh', '.py', '.service', '.path', '.js') and
            not output.is_relative_to(STATE / 'choices'), "expected a separate app theme")
    if app['output'].startswith('vim/'):
        require(folder.name == 'vim' and app['activation'] == 'manual', 'reserved Vim theme')
    if app['output'].startswith('t3/'):
        require(folder.name == 't3' and app['activation'] == 'manual', 'reserved T3 theme')
    template = (folder / 'template').read_text()
    require(not template.startswith('#!') and not re.search(r'<\*(?! (?:if {{is_dark_mode}}|else|endif) \*>)', template),
            "templates may only use color values and a mode conditional")
    require('{{' not in re.sub(r'{{(?:mode|is_dark_mode|colors\.\w+\.(?:light|dark|default)\.hex(?:_stripped)?)}}', '', template),
            "unsupported template expression")
    require(app['format'] == {'.json': 'json', '.toml': 'toml'}.get(output.suffix, 'text'), "wrong output format")
    require(app['output'] == 'config/yazi/flavors/kde-expressive.yazi/flavor.toml' or
            'kde-expressive' in output.name or output.name in ('theme.json', 'package.json'),
            "put kde-expressive in the name of the theme file")
    require(app['contrast'] and all(isinstance(pair, list) and len(pair) == 2 and
            all(re.fullmatch(r'\w+', role) for role in pair) for pair in app['contrast']), "invalid contrast pairs")
    used = set(re.findall(r'{{colors\.(\w+)\.', template))
    paired = {role for pair in app['contrast'] for role in pair}
    decorative = app.get('decorative', [])
    require(isinstance(decorative, list) and all(isinstance(role, str) for role in decorative),
            "decorative must be a list of color roles")
    require(set(decorative) <= used - paired, "decorative roles must be used and unpaired")
    missing = used - paired - set(decorative)
    require(not missing, f"missing contrast pairs for {', '.join(sorted(missing))}")
    seen = set()
    for spec in app.get('settings', []):
        require(set(spec) == {'method', 'file', 'key', 'value'} and spec['method'] in ('json', 'nested', 'toml', 'ini', 'include', 'environment', 'preset'),
                "unknown settings method")
        file = path(spec['file'], settings=True)
        require(file != output and file not in seen and re.fullmatch(r'[\w-]+(?:\.[\w-]+)?', spec['key'])
                and spec['value'].isprintable(), "invalid setting")
        if spec['method'] != 'environment':
            require(len(Path(spec['file']).parts) >= 3 and Path(spec['file']).parts[1] not in
                    ('systemd', 'environment.d', 'autostart', 'applications', 'kde-expressive', 'kde-expressive-apps'),
                    "expected an app settings file")
        method, key, value = spec['method'], spec['key'], spec['value']
        if method == 'preset':
            require(key == folder.name and key in PRESETS and value == 'kde-expressive' and
                    (spec['file'], app['output']) == tuple('config/' + p for p in PRESETS[key][:2]),
                    'invalid theme selector')
        elif method == 'environment':
            require(key == 'FZF_DEFAULT_OPTS_FILE' and value == '{output}' and app['output'] == 'config/fzf/kde-expressive'
                    and file == CONFIG / 'environment.d/90-kde-expressive-fzf.conf', "unsupported environment variable")
        elif method in ('include', 'toml'):
            suffix, expected = ('.conf', 'include') if method == 'include' else ('.toml', 'general.import')
            require(key == expected and value == output.name == 'kde-expressive' + suffix
                    and file.suffix == suffix and file.parent == output.parent, "invalid color include")
        elif method == 'ini' and key == 'Appearance.Theme':
            require(folder.name == 'obs' and spec['file'] == 'config/obs-studio/user.ini' and
                    app['output'] == 'config/obs-studio/themes/kde-expressive.ovt' and
                    value == 'org.kdeexpressive.Yami', "invalid OBS theme")
        elif key == 'theme.name':
            require(folder.name == 'opencode' and method == 'nested' and value == 'kde-expressive' and
                    spec['file'] == 'config/opencode/cli.json', "invalid OpenCode theme")
        elif method == 'nested':
            require(key == 'defaultSettings.customThemesPath' and value == '{folder}' and output.suffix == '.css'
                    and file == CONFIG / 'heroic/config.json' and output.parent == file.parent / 'themes',
                    "invalid theme folder")
        else:
            require((method == 'ini' and key in ('color_theme', 'General.ApplicationTheme')
                     and file.suffix in ('.conf', '.cfg')) or
                    (method == 'json' and key in ('theme', 'colorscheme', 'color_scheme', 'workbench.colorTheme', 'themeFile')
                     and file.name in ('settings.json', 'config.json', 'Preferences.sublime-settings')), "expected a theme setting")
            require(value in ('KDE Expressive', 'KDEExpressive', 'kde-expressive', '"kde-expressive"', 'kde-expressive.css',
                              'kde-expressive.sublime-color-scheme', 'kde-expressive.json'),
                    "invalid theme name")
        seen.add(file)
    return app


def detected(app):
    return any(path(item).exists() if '/' in item else shutil.which(item) for item in app['detect'])


def processes(app):
    guards = app.get('close', [])
    if guards:
        for proc in Path('/proc').glob('[0-9]*'):
            try:
                if proc.stat().st_uid != os.getuid():
                    continue
                name = (proc / 'comm').read_text().strip()
                for guard in guards:
                    command, _, arg = guard.partition(':')
                    if name == command and (not arg or arg.encode() in (proc / 'cmdline').read_bytes()):
                        yield int(proc.name)
            except OSError:
                continue


def running(app):
    return any(processes(app))


def matugen(config, palette):
    command = ['matugen', 'json', '/dev/stdin', '--config', config, '--quiet']
    if config == CUSTOM:
        command.append('--continue-on-error')  # one user config may have many templates
    subprocess.run(command, input=palette, text=True, timeout=15, check=True)


TINTED = ('t3', 'meld', 'qutebrowser', 'sublime-text', 'vscode', 'codium')


def tint_palette(palette):
    # Opaque blends for hover, selection, status and changed-line backgrounds.
    data = json.loads(palette)
    colors = data['colors']
    for name, top, base, light, dark in (
        ('action_hover', 'surface', 'primary', 9, 12),
        ('selected', 'secondary_container', 'surface_container', 31, 40),
        ('error_tint', 'error', 'surface', 12, 12),
        ('warning_tint', 'color3', 'surface', 12, 12),
        ('update_tint', 'primary', 'surface', 12, 12),
        ('match_tint', 'color3', 'surface', 30, 30),
        ('insert_tint', 'color2', 'surface', 12, 12),
        ('replace_tint', 'color4', 'surface', 12, 12),
        ('inline_tint', 'color4', 'surface', 30, 25),
        # Syntax colors that stay readable on all of the backgrounds above.
        ('keyword_ink', 'primary', 'on_surface', 70, 85),
        ('comment_ink', 'on_surface_variant', 'on_surface', 70, 85),
        ('string_ink', 'color2', 'on_surface', 70, 85),
        ('constant_ink', 'color3', 'on_surface', 70, 85),
        ('type_ink', 'color6', 'on_surface', 70, 85),
    ):
        colors[name] = {}
        for mode, amount in (('light', light), ('dark', dark)):
            a, b = (bytes.fromhex(colors[k][mode]['color'][1:]) for k in (top, base))
            blend = bytes(round((x * amount + y * (100 - amount)) / 100) for x, y in zip(a, b))
            colors[name][mode] = {'color': '#' + blend.hex()}
        colors[name]['default'] = colors[name][data['mode']]
    return json.dumps(data)


def render(folder, app, palette):
    if folder.name in TINTED:
        palette = tint_palette(palette)
    with tempfile.TemporaryDirectory() as work:
        config = Path(work) / 'config.toml'
        template = json.dumps(str(folder / 'template'), ensure_ascii=False)
        config.write_text(f'[config]\n[templates.app]\ninput_path = {template}\noutput_path = "theme"\n')
        matugen(config, palette)
        result = config.with_name('theme').read_text()
    require(result.strip() and not re.search(r'{{|<\*', result), "empty or unresolved template")
    if app['format'] == 'json':
        parsed = json.loads(result)
        if app['activation'] == 'accent':
            require(set(parsed) == {'accent'} and re.fullmatch(colors_only.HEX, parsed['accent']), 'invalid accent')
        if app['output'].endswith('/package.json'):
            require(set(parsed) <= {'name', 'displayName', 'publisher', 'version', 'engines', 'categories',
                                    'contributes', 'colors', 'tokenColors'} and
                    set(parsed['contributes']) == {'themes'} and
                    all(t['path'] == './package.json' for t in parsed['contributes']['themes']),
                    "only self-contained color themes are supported")
    colors_only.validate(app['output'], result, manual=app['activation'] == 'manual')
    return result
