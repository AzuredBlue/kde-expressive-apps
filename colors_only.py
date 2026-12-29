"""These files are read as application configuration. Accept only color declarations."""
import re
import tomllib

HEX = r'#[0-9a-fA-F]{6}'
KITTY = set("""
foreground background selection_foreground selection_background cursor cursor_text_color url_color
active_border_color inactive_border_color bell_border_color active_tab_foreground active_tab_background
inactive_tab_foreground inactive_tab_background scrollbar_handle_color scrollbar_track_color
""".split()) | {f'color{i}' for i in range(16)}


def validate(output, result):
    if output.endswith('.json'):
        return  # structured theme data, checked separately
    if output.endswith('.toml'):
        data = tomllib.loads(result)
        if set(data) == {'colors'} and data['colors'] and all(
            group in ('primary', 'cursor', 'selection', 'normal', 'bright', 'dim', 'vi_mode_cursor')
            and isinstance(table, dict) and table
            and all(re.fullmatch('[a-z_]+', key) and isinstance(value, str) and re.fullmatch(HEX, value)
                    for key, value in table.items()) for group, table in data['colors'].items()
        ):
            return
    elif output.endswith('.conf'):
        if all(re.fullmatch(r'[a-z0-9_]+[ \t]+' + HEX, line) and line.split()[0] in KITTY
               for line in result.strip().split('\n')):
            return
    elif output == 'config/fzf/kde-expressive':
        item = rf'[a-z-]+\+?:{HEX}'
        if re.fullmatch(rf'--color={item}(?:,{item})*\n?', result):
            return
    elif output.endswith('.css'):
        # No CSS escapes, imports, external resources or arbitrary selectors.
        color = rf'(?:{HEX}(?:[a-fA-F0-9]{{2}})?|var\(--[a-z0-9-]+\))'
        gradient = rf'linear-gradient\(\s*90deg,(?:\s*{color} -?\d+(?:px|%),?){{3}}\s*\)'
        declaration = rf'--[a-z0-9-]+:\s*(?:{color}|{gradient});\s*'
        if re.fullmatch(rf'body\.kde-expressive\s*\{{\s*(?:{declaration})+\}}\s*', result):
            return
    elif output.endswith('.theme'):
        if all(re.fullmatch(rf'theme\[[a-z_]+\]="(?:{HEX})?"', line) for line in result.splitlines()):
            return
    elif output.endswith('.micro'):
        if all(re.fullmatch(rf'color-link [a-z.-]+ "{HEX}(?:,{HEX})?"', line) for line in result.splitlines()):
            return
    raise ValueError(f"{output}: expected only supported color declarations")
