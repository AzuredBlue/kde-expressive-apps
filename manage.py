"""One journal per app. Accent adapters also track the last color written."""
import accents
import hashlib
import json
import live
import os
import stat
import tempfile
from pathlib import Path

from catalog import STATE, path, render, require, running
from overrides import check_overrides
from settings import edit

JOURNALS = STATE / "choices"
OPENCODE = 'config/opencode/cli.json'


def read(file):
    return file.read_bytes().decode() if file.exists() else ''


def write(file, text, exclusive=False, times=None):
    file.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=file.parent, delete=False) as handle:
        temp = Path(handle.name)
        try:
            if file.exists():
                os.fchmod(handle.fileno(), stat.S_IMODE(file.stat().st_mode))
            handle.write(text.encode())
            handle.flush()
            if times:
                os.utime(handle.fileno(), ns=times)
            os.fsync(handle.fileno())
            if exclusive:
                os.link(temp, file)
            else:
                temp.replace(file)
        finally:
            temp.unlink(missing_ok=True)


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def journal(folder):
    return JOURNALS / (folder.name + '.json')


def load(folder):
    state = json.loads(read(journal(folder)) or 'null')
    if state and folder.name == 'opencode':
        adopt_opencode(state)
    return state


def adopt_opencode(state):
    """Older versions set the theme in tui.json. OpenCode 2 copies that into cli.json once."""
    state['close'] = []
    if [record['spec']['file'] for record in state['edits']] != ['config/opencode/tui.json']:
        return
    file = path(OPENCODE, settings=True).resolve()
    spec = dict(method='nested', file=OPENCODE, key='theme.name', value='kde-expressive')
    if edit(read(file), spec)[0] == read(file):  # the copied value is ours too
        old = state['edits'][0]['undo'].get('old')
        undo = dict(old=old) if old else dict(insert='"theme": {"name": "kde-expressive"}', parent=True)
        state['edits'].append(dict(spec=spec, target=str(file), undo=undo, existed=True))


def conflict(output, state):
    if output.is_symlink() or output.exists() and (not state or not output.is_file() or
            digest(read(output)) not in (state.get('hash'), state.get('pending'))):
        return f"Keeping your own file: {output}"
    return ''


def check_file(file):
    if file.exists():
        info = file.stat()
        require(file.is_file() and info.st_uid == os.getuid() and info.st_nlink == 1 and
                info.st_mode & 0o200, f"cannot safely edit {file}")


def prepare(name, app, output):
    changes = []
    for spec in app.get('settings', []):
        spec = dict(spec, value=spec['value'].replace('{folder}', str(output.parent)))
        link = path(spec['file'], settings=True)
        file = link.resolve(strict=link.is_symlink())
        if spec['method'] == 'environment':
            require(not file.exists() and os.getenv(spec['key']) in (None, '', str(output)), "keeping your custom environment variable")
            require(not any(c in str(output) for c in '$"\\\n'), "unsupported environment path")
            spec['value'] = '"' + str(output) + '"'
        if spec['method'] == 'preset':
            spec['value'] = str(output)
            legacy = {'tmux': '.tmux.conf', 'wezterm': '.wezterm.lua'}.get(spec['key'])
            if legacy:
                require(not (Path.home() / legacy).exists(), f'keeping existing ~/{legacy}')
            if spec['key'] == 'ghostty':
                require(not link.with_suffix('.ghostty').exists(), 'keeping existing config.ghostty')
            if spec['key'] == 'neovim':
                require(not link.with_suffix('.vim').exists(), 'use colorscheme kde-expressive in init.vim')
        if spec['file'] == OPENCODE and not file.exists():
            # OpenCode 2 copies version 1 settings into this file, but only while it does not exist.
            old = Path(os.getenv('XDG_STATE_HOME') or Path.home() / '.local/state') / 'opencode/kv.json'
            require(not old.exists() and not link.with_name('tui.json').exists(),
                    'pick any theme once with /themes in OpenCode 2, then rerun install.sh')
        check_file(file)
        before = read(file)
        check_overrides(name, link, before)
        after, undo = edit(before, spec)
        if before != after:
            record = dict(spec=spec, target=str(file), undo=undo, existed=file.exists())
            if not before.strip():
                record['blank'] = before
            changes.append((record, before, after))
    return changes


def restore(state):
    changes = []
    for record in state['edits']:
        spec = record['spec']
        file = path(spec['file'], settings=True).resolve()
        require(str(file) == record['target'], f"settings symlink changed: {file}")
        if not file.exists():
            continue
        check_file(file)
        before = read(file)
        after, _ = edit(before, spec, record['undo'])
        if before == after:
            continue
        if spec['method'] in ('json', 'nested') and after.strip() == '{}' and 'blank' in record:
            after = record['blank']
        changes.append((file, before, after, record['existed']))
    for file, before, after, existed in changes:
        require(read(file) == before, f"{file} changed during removal")
        if not existed and not after.strip():
            file.unlink()
        else:
            write(file, after)


def disable(folder, state):
    if state['edits']:
        require(not running(state), "close the app first, then retry")
    if state.get('accent'):
        accents.apply(folder, state, None, lambda: None)
    state['phase'] = 'removing'
    write(journal(folder), json.dumps(state))
    restore(state)
    if state.get('registered') and not live.unregister(folder.name):
        print('Remove KDE Expressive from the extensions in your editor.')
    output = path(state['output'])
    if warning := conflict(output, state):
        print(warning)
    else:
        output.unlink(missing_ok=True)
    for name in state['directories']:
        try:
            path(name).rmdir()
        except OSError:
            pass  # the app added files of its own
    journal(folder).unlink()


def update(folder, app, palette, setup=False):
    state = load(folder)
    if state and state['phase'] != 'active':
        require(setup, "interrupted change, rerun install.sh")
        disable(folder, state)
        state = None
    if (state and setup and folder.name == 'opencode' and path(OPENCODE, settings=True).exists() and
            [record['spec']['file'] for record in state['edits']] not in ([], [OPENCODE])):
        disable(folder, state)  # turned on for version 1, start again with the version 2 file
        state = None
    if not state and not setup:
        return
    output = path(app['output'])
    require(not state or state['output'] == app['output'], "disable the old theme first")
    if problem := conflict(output, state):
        raise ValueError(problem)
    theme = render(folder, app, palette)
    changes = []
    if not state:
        require(not running(app), "close the app and rerun install.sh")
        changes = prepare(folder.name, app, output)
        directories = set()
        for name in [app['output'], *(entry[0]['spec']['file'] for entry in changes)]:
            parent = Path(name).parent
            while len(parent.parts) > 1 and not path(str(parent), settings=True).exists():
                directories.add(str(parent))
                parent = parent.parent
        state = dict(phase='enabling', output=app['output'], directories=sorted(directories, reverse=True),
                     close=app.get('close', []), edits=[change[0] for change in changes])
    if app['activation'] == 'accent':
        state.update(accent=True, retry=True)
    if state.get('hash') == digest(theme) and output.exists() and not state.get('pending'):
        if state.get('accent'):
            follow(folder, state, theme)
        return
    # Journal before replacing either file. Both hashes are ours if interrupted mid-rename.
    state['pending'] = digest(theme)
    write(journal(folder), json.dumps(state))
    if problem := conflict(output, state):
        raise ValueError(problem)
    write(output, theme, exclusive=state['phase'] == 'enabling' or not output.exists())
    for record, before, after in changes:
        file = Path(record['target'])
        check_file(file)
        require(path(record['spec']['file'], settings=True).resolve() == file and read(file) == before,
                f"{file} changed during installation")
        write(file, after, exclusive=not record['existed'])
    state['hash'] = state.pop('pending')
    state['phase'] = 'active'
    write(journal(folder), json.dumps(state))
    if state.get('accent'):
        follow(folder, state, theme)
    else:
        live.reload(folder.name, output)


def register(folder, app):
    """Add the theme to the editor once. Returns False if the user has to do it."""
    state = load(folder)
    if not state.get('registered'):
        if not live.register(folder.name, path(app['output'])):
            return False
        state['registered'] = True
        write(journal(folder), json.dumps(state))
    return True


def follow(folder, state, theme):
    def save():
        write(journal(folder), json.dumps(state))

    save()
    try:
        accents.apply(folder, state, json.loads(theme)['accent'].lower(), save)
    except (ConnectionError, TimeoutError, BlockingIOError) as error:
        print(f'{folder.name}: {error}. Will retry.')
        return
    state.pop('retry', None)
    save()
