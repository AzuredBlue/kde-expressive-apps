"""Fixed destinations for apps that store a single color instead of a theme."""
import json
import os
from http.client import HTTPConnection, HTTPException
from pathlib import Path

from catalog import CONFIG, require, running
from settings import json_edit, json_object


def request(body=None):
    connection = HTTPConnection('127.0.0.1', 8085, timeout=10)
    try:
        connection.request('GET' if body is None else 'POST', '/api/settings', body,
                           {'Content-Type': 'application/json'})
        response = connection.getresponse()
        require(200 <= response.status < 300, 'Kisetsu rejected the settings request')
        if body is None:
            return json.load(response)
    except HTTPException as error:
        raise OSError(str(error)) from error
    finally:
        connection.close()


def apply(folder, state, color, save):
    from manage import check_file, read, write

    removing = color is None
    if state.get('paused') or removing and 'last' not in state:
        return
    if folder.name == 'kisetsu':
        data = request()
        current = data['accent_color'].lower()
        if 'last' in state and current not in (state['last'], state.get('previous')):
            state['paused'] = True
            return
        state.setdefault('original', data['accent_color'])
        desired = state['original'] if removing else color
        if current != desired.lower():
            state.update(previous=current, last=desired.lower())
            save()
            request(json.dumps({'accent_color': desired}))
        state.update(last=desired.lower())
        state.pop('previous', None)
        return

    require(folder.name == 'tana', 'unknown accent adapter')
    if running({'close': ['tana']}):
        raise BlockingIOError('close tana first')
    cache = Path(os.getenv('XDG_CACHE_HOME') or Path.home() / '.cache')
    user = CONFIG / 'tana/user.json'
    boot = cache / 'tana/boot.json'
    if not user.exists() and not removing:
        raise BlockingIOError('start and close tana first')
    seed = None if removing else int(color[1:], 16)
    changes = []
    for file, keys in [(user, ['settings', 'theme_seed']), (boot, ['theme_seed'])]:
        if not file.exists():
            continue
        require(not file.is_symlink(), f'keeping symlink {file}')
        check_file(file)
        stat = file.stat()
        text = read(file)
        current = json_object(text, keys)[3]
        entry = state.setdefault('values', {}).get(file.name)
        if entry and current not in (entry['last'], entry.get('previous', entry['last'])):
            if file == user:
                state['paused'] = True
                return
            continue
        if removing:
            if not entry or not entry['undo']:
                continue
            after, _ = json_edit(text, keys, entry['last'], entry['undo'])
        else:
            after, undo = json_edit(text, keys, seed, None)
            if entry and entry['undo']:
                undo = entry['undo']
                if 'insert' in undo and seed != current:
                    # Preserve the exact insertion so removal also removes its whitespace.
                    undo['insert'] = undo['insert'].replace(str(entry['last']), str(seed))
            state['values'][file.name] = dict(last=seed, previous=current, undo=undo)
        if text != after:
            changes.append((file, text, after, (stat.st_atime_ns, stat.st_mtime_ns)))
    if not removing:
        state['last'] = seed
        save()
    for file, text, after, times in changes:
        require(read(file) == text and not running({'close': ['tana']}), 'tana changed during update')
        write(file, after, times=times)
    for entry in state.get('values', {}).values():
        entry.pop('previous', None)
