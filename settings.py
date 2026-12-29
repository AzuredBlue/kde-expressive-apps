"""Small reversible edits. Store only a value or inserted fragment, never a settings file."""
import json
import re
import tomllib


def unique(items):
    if len(dict(items)) != len(items):
        raise ValueError("ambiguous duplicate JSON keys")
    return dict(items)


def json_object(text, path):
    # Mask JSONC comments without moving offsets. A quoted URL is not a comment.
    tokens = r'"(?:\\.|[^"\\])*"|//[^\r\n]*|/\*[\s\S]*?\*/'
    clean = re.sub(tokens, lambda m: m[0] if m[0][0] == '"' else " " * len(m[0]), text)
    clean = re.sub(r'"(?:\\.|[^"\\])*"|,(?=\s*[}\]])', lambda m: ' ' if m[0] == ',' else m[0], clean)
    value = json.loads(clean, object_pairs_hook=unique)
    decoder = json.JSONDecoder()

    def skip(i):
        return i + len(clean[i:]) - len(clean[i:].lstrip())

    start = skip(0)
    for key in path:
        if not isinstance(value, dict):
            raise ValueError("expected a JSON object")
        i = first = skip(start + 1)
        while clean[i] != '}':
            name, end = decoder.raw_decode(clean, i)
            pos = skip(skip(end) + 1)
            item, end = decoder.raw_decode(clean, pos)
            if name == key:
                value, start = item, pos
                break
            i = skip(end)
            if clean[i] == ',':
                i = skip(i + 1)
        else:
            return first, None, None, None, key
    return i, start, end, value, key


def json_edit(text, path, value, undo):
    raw = text if text.strip() else '{}'
    i, start, end, current, name = json_object(raw, path)
    if start is None:
        if undo is not None:
            return text, None
        new = {path[-1]: value} if name != path[-1] else value
        insertion = json.dumps(name) + ': ' + json.dumps(new)
        if raw[i] != '}':
            insertion += ', '
        return raw[:i] + insertion + raw[i:], dict(insert=insertion, parent=name != path[-1])
    if undo is None:
        if current == value:
            return text, None
        if isinstance(current, (list, dict)) and re.search(r'//|/\*', raw[start:end]):
            raise ValueError("the previous setting contains comments")
        return raw[:start] + json.dumps(value) + raw[end:], dict(old=raw[start:end])
    if current != value:
        return text, None
    if 'old' in undo:
        return raw[:start] + undo['old'] + raw[end:], None
    if undo['parent']:
        # Delete an object we created only while it has no other members.
        parent = json_object(raw, path[:-1])
        if len(parent[3]) == 1:
            i, _, end, _, _ = parent
    if raw.startswith(undo['insert'], i):
        candidate = raw[:i] + raw[i+len(undo['insert']):]
        try:
            json_object(candidate, path)
            return candidate, None
        except ValueError:
            pass  # another key now needs its adjoining comma removed
    # Another tool may have reformatted or reordered the file.
    tail = re.match(r'\s*,', raw[end:])
    if tail:
        end += tail.end()
    elif comma := re.search(r',\s*$', raw[:i]):
        i = comma.start()
    result = raw[:i] + raw[end:]
    json_object(result, path)
    return result, None


def line_edit(text, method, key, value, undo):
    newline = '\r\n' if '\r\n' in text else '\n'
    section, _, key = key.rpartition('.')
    start, stop = 0, len(text)
    header = ''
    if section:
        groups = list(re.finditer(r'(?m)^\[([^\]]+)\][ \t]*\r?$', text))
        matches = [i for i, g in enumerate(groups) if g[1] == section]
        if len(matches) > 1:
            raise ValueError("duplicate section")
        if matches:
            n = matches[0]
            start = groups[n].end()
            if n + 1 < len(groups):
                stop = groups[n+1].start()
        else:
            header = f'[{section}]' + newline
            start = stop
    if method == 'include':
        pattern = rf'(?m)^[ \t]*include[ \t]+({re.escape(value)})[ \t]*\r?$'
        line = 'include ' + value
    else:
        pattern = rf'(?m)^[ \t]*{re.escape(key)}[ \t]*=[ \t]*("[^"\r\n]*"|[^#;\s]*)[ \t]*(?:[#;].*)?\r?$'
        line = key + ('=' if section or method == 'environment' else ' = ') + value
    matches = list(re.finditer(pattern, text[start:stop]))
    if len(matches) > 1:
        raise ValueError("ambiguous settings")
    if matches:
        m = matches[0]
        if undo is None and m[1] != value:
            return text[:start+m.start(1)] + value + text[start+m.end(1):], dict(old=m[1])
        if undo is not None and m[1] == value:
            if 'old' in undo:
                return text[:start+m.start(1)] + undo['old'] + text[start+m.end(1):], None
            a, b = start + m.start(), start + m.end()
            if text[b:b+1] == '\n':
                b += 1
            if undo.get('header') and not text[b:stop].strip() and text[:a].endswith(undo['header']):
                a -= len(undo['header'])
            if undo.get('separator') and text[:a].endswith(newline) and not text[b:]:
                a -= len(newline)
            return text[:a] + text[b:], None
        return text, None
    if undo is not None:
        return text, None
    if method == 'ini' and re.search(rf'(?m)^\s*{re.escape(key)}\s*=', text[start:stop]):
        raise ValueError("unrecognized setting")
    sep = newline if stop and text[stop-1] != '\n' else ''
    return text[:stop] + sep + header + line + newline + text[stop:], dict(header=header, separator=sep)


def toml_edit(text, key, value, undo):
    imports = tomllib.loads(text).get("general", {}).get("import", [])
    if not isinstance(imports, list):
        raise ValueError("expected an import list")
    if (value in imports) == (undo is None):
        return text, None
    token = json.dumps(value)
    if undo and 'line' in undo and text.count(undo['line']) == 1:
        reduced = text.replace(undo['line'], '', 1)
        if imports == [value] and 'import' not in tomllib.loads(reduced).get('general', {}):
            return reduced, None
    entry = re.search(r'(?m)^[ \t]*(?:general\.)?import[ \t]*=[ \t]*\[([^\]\n]*)\]', text)
    if entry:
        if tomllib.loads('v=[' + entry[1] + ']')['v'] != imports:
            raise ValueError("ambiguous imports")
        items = entry[1]
        if undo is None:
            sep = ', ' if imports and not items.rstrip().endswith(',') else ''
            items += sep + token
        else:
            if items.count(token) != 1:
                raise ValueError("imports were reformatted")
            items = re.sub(r'(?:, *)?' + re.escape(token), '', items, count=1)
            if items.lstrip().startswith(','):
                items = items.lstrip()[1:]
        result = text[:entry.start(1)] + items + text[entry.end(1):]
        record = {}
    elif undo is None and not imports:
        group = re.search(r'(?m)^\[general\][ \t]*(?:#.*)?(?:\r?\n|$)', text)
        newline = '\r\n' if '\r\n' in text else '\n'
        pos = group.end() if group else 0
        prefix = newline if pos and not text[:pos].endswith('\n') else ''
        line = prefix + ('import' if group else key) + ' = [' + token + ']' + newline
        result, record = text[:pos] + line + text[pos:], dict(line=line)
    else:
        raise ValueError("complex import list")
    parsed = tomllib.loads(result)['general']['import']
    if parsed != (imports + [value] if undo is None else [v for v in imports if v != value]):
        raise ValueError("ambiguous import edit")
    return result, record


def edit(text, spec, undo=None):
    method, key, value = (spec[k] for k in ('method', 'key', 'value'))
    if method in ('json', 'nested'):
        return json_edit(text, key.split('.') if method == 'nested' else [key], value, undo)
    if method == 'toml':
        return toml_edit(text, key, value, undo)
    return line_edit(text, method, key, value, undo)
