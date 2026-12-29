"""Read app descriptions and render them without any app-supplied commands or hooks."""
import json
import os
import re
import shutil
import subprocess
import tempfile
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONFIG = Path(os.getenv("XDG_CONFIG_HOME") or Path.home() / ".config")
DATA = Path(os.getenv("XDG_DATA_HOME") or Path.home() / ".local/share")
STATE = DATA / "kde-expressive-apps"
PALETTE = DATA / "kde-expressive/matugen.json"
CUSTOM = CONFIG / "kde-expressive/config.toml"
ROOTS = {"config": CONFIG, "data": DATA}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def path(name, settings=False):
    root, _, rest = name.partition('/')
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
    require(set(app) - {'close', 'settings', 'register'} == fields, "missing or unknown fields")
    for field in fields - {'detect', 'contrast'}:
        value = app[field]
        require(isinstance(value, str) and value.strip() and value.isprintable(), f"invalid {field}")
    require(app['status'] in ('tested', 'community') and app['format'] in ('text', 'toml', 'json'), "invalid status or format")
    require(app['activation'] in ('settings', 'manual') and
            (app['activation'] == 'settings') == bool(app.get('settings')), "invalid activation")
    require(isinstance(app.get('register', False), bool), "invalid registration flag")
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
    template = (folder / 'template').read_text()
    require(not template.startswith('#!') and not re.search(r'<\*(?! (?:if {{is_dark_mode}}|else|endif) \*>)', template),
            "templates may only use color values and a mode conditional")
    if output.suffix in ('.json', '.toml'):
        require(app['format'] == output.suffix[1:], "wrong output format")
    require(app['contrast'] and all(isinstance(pair, list) and len(pair) == 2 and
            all(re.fullmatch(r'\w+', role) for role in pair) for pair in app['contrast']), "invalid contrast pairs")
    seen = set()
    for spec in app.get('settings', []):
        require(set(spec) == {'method', 'file', 'key', 'value'} and spec['method'] in ('json', 'nested', 'toml', 'ini', 'include', 'environment'),
                "unknown settings method")
        file = path(spec['file'], settings=True)
        require(file != output and file not in seen and re.fullmatch(r'[\w-]+(?:\.[\w-]+)?', spec['key'])
                and spec['value'].isprintable(), "invalid setting")
        if spec['method'] != 'environment':
            require(len(Path(spec['file']).parts) >= 3 and Path(spec['file']).parts[1] not in
                    ('systemd', 'environment.d', 'autostart', 'applications', 'kde-expressive', 'kde-expressive-apps'),
                    "expected an app settings file")
        if spec['method'] == 'environment':
            require(spec['key'] == 'FZF_DEFAULT_OPTS_FILE' and spec['value'] == '{output}'
                    and file == CONFIG / 'environment.d/90-kde-expressive-fzf.conf', "unsupported environment variable")
        if spec['method'] == 'toml':
            require(spec['key'] == 'general.import', "only general.import is supported")
        if spec['method'] == 'include':
            require(spec['key'] == 'include' and spec['value'] == output.name, "invalid include")
        seen.add(file)
    return app


def detected(app):
    return any(path(item).is_dir() if '/' in item else shutil.which(item) for item in app['detect'])


def running(app):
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
                        return True
            except OSError:
                continue
    return False


def matugen(config, palette):
    command = ['matugen', 'json', '/dev/stdin', '--config', config, '--quiet']
    if config == CUSTOM:
        command.append('--continue-on-error')  # one user config may have many templates
    subprocess.run(command, input=palette, text=True, timeout=15, check=True)


def render(folder, app, palette):
    with tempfile.TemporaryDirectory() as work:
        config = Path(work) / 'config.toml'
        template = json.dumps(str(folder / 'template'), ensure_ascii=False)
        config.write_text(f'[config]\n[templates.app]\ninput_path = {template}\noutput_path = "theme"\n')
        matugen(config, palette)
        result = config.with_name('theme').read_text()
    require(result.strip() and not re.search(r'{{|<\*', result), "empty or unresolved template")
    if app['format'] == 'json':
        parsed = json.loads(result)
        if app['output'].endswith('/package.json'):
            require(set(parsed) <= {'name', 'displayName', 'publisher', 'version', 'engines', 'categories',
                                    'contributes', 'colors', 'tokenColors'} and
                    set(parsed['contributes']) == {'themes'} and
                    all(t['path'] == './package.json' for t in parsed['contributes']['themes']),
                    "only self-contained color themes are supported")
    if app['format'] == 'toml':
        tomllib.loads(result)
    return result
