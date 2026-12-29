"""These files are read as application configuration. Accept only color declarations."""
import re
import tomllib

HEX = r'#[0-9a-fA-F]{6}'
KITTY = set("""
foreground background selection_foreground selection_background cursor cursor_text_color url_color
active_border_color inactive_border_color bell_border_color active_tab_foreground active_tab_background
inactive_tab_foreground inactive_tab_background scrollbar_handle_color scrollbar_track_color
""".split()) | {f'color{i}' for i in range(16)}


def plain_colors(result):
    name = r'[A-Za-z_][A-Za-z0-9_-]*'
    section = rf'\[{name}(?:\.{name})*\]'
    assignment = rf'({name})(?:[ \t]*=[ \t]*|[ \t]+)(["\']?){HEX}\2'
    found = False
    for raw in result.split('\n'):
        line = raw.strip(' \t\r')
        if not line or line.startswith(('#', ';')) or re.fullmatch(section, line):
            continue
        match = re.fullmatch(assignment, line)
        if not match or match[1].lower() in {'include', 'import', 'source', 'exec', 'command', 'shell'}:
            return False
        found = True
    return found


def validate(output, result, manual=False):
    if output == 'config/obs-studio/themes/kde-expressive.ovt':
        header = ("@OBSThemeMeta {\n    name: 'KDE Expressive';\n    id: 'org\\.kdeexpressive\\.Yami';\n"
                  "    extends: 'com\\.obsproject\\.Yami(?:\\.Light)?';\n    dark: '(?:true|false)';\n}\n@OBSThemeVars {\n")
        keys = (
            'grey4|grey5|bg_base|input_bg|input_bg_hover|input_bg_focus|grey2|grey3|grey6|grey7|'
            'bg_window|button_bg|grey8|bg_preview|button_bg_hover|button_bg_down|button_bg_disabled|'
            'text|text_light|text_inactive|palette_highlightedText|text_muted|text_disabled|primary|'
            'primary_light|primary_dark|primary_darker|list_item_bg_hover|list_item_bg_selected|'
            'tab_bg_down|primary_lighter|blue1|blue2|palette_link|palette_linkVisited|red1|red2|'
            'red3|yellow1|yellow3|red6|yellow6'
        )
        if re.fullmatch(header + rf"(?:    --(?:{keys}): {HEX};\n)+}}\n\.text-bright \{{ color: {HEX}; \}}\n?", result):
            return
        raise ValueError("invalid OBS variant")
    if output in ('config/vesktop/themes/kde-expressive.theme.css', 'config/Vencord/themes/kde-expressive.theme.css'):
        header = '/**\n * @name KDE Expressive\n * @description Wallpaper colors for Discord.\n */\n.theme-dark, .theme-light {\n'
        keys = (
            'background-primary|background-base-lowest|background-base-low|chat-background-default|'
            'bg-base-primary|background-secondary|background-base-lower|bg-base-secondary|'
            'channeltextarea-background|input-background|background-tertiary|background-floating|'
            'bg-base-tertiary|background-modifier-hover|background-modifier-selected|'
            'background-mod-subtle|background-mod-strong|text-normal|text-default|header-primary|'
            'interactive-active|interactive-hover|channels-default|text-muted|text-subtle|'
            'header-secondary|interactive-normal|interactive-muted|input-placeholder-text|text-link|'
            'text-brand|text-danger|text-feedback-critical|text-warning|text-feedback-warning'
        )
        if re.fullmatch(re.escape(header) + rf'(?:  --(?:{keys}): {HEX};\n)+}}\n?', result):
            return
        raise ValueError("invalid Discord theme")
    if pattern := LINES.get(output.removeprefix("config/")):
        if output.endswith(".toml"):
            tomllib.loads(result)
        if all(re.fullmatch(pattern, line) for line in result.removesuffix("\n").split("\n")):
            return
        raise ValueError(f"{output}: unsupported color directive")
    if output.endswith('.json'):
        return  # structured theme data, checked separately
    if (manual and output.endswith(('.conf', '.ini', '.toml')) and
            output not in ('config/kitty/kde-expressive.conf', 'config/alacritty/kde-expressive.toml')):
        if output.endswith('.toml'):
            tomllib.loads(result)
        if plain_colors(result):
            return
    elif output.endswith('.toml'):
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
        if re.fullmatch(rf'--color=(?:dark|light),{item}(?:,{item})*\n?', result):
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


# Full lines only. These files double as app configuration or editor commands.
LINES = {
    'data/ghostwriter/themes/kde-expressive.json': (
        rf'\{{|    "(?:light|dark)": \{{|(?:    )?\}},?|        "[a-z]+": "{HEX}",?'
    ),
    'television/themes/kde-expressive.toml': rf'[a-z_]+ = "{HEX}"',
    'clipse/kde-expressive.json': rf'\{{|\}}|    "useCustom": true,|    "[A-Za-z]+": "{HEX}",?',
    'vim/colors/kde-expressive.vim': (
        r"set background=(?:light|dark)|highlight clear|let g:colors_name = 'kde-expressive'|"
        rf"highlight [A-Za-z]+ cterm=(NONE|underline) gui=\1 guifg=(?:{HEX}|NONE) guibg=(?:{HEX}|NONE)"
    ),
    'dunst/dunstrc.d/90-kde-expressive.conf': (
        rf'\[urgency_(?:low|normal|critical)\]|(?:background|foreground|frame_color|highlight) = "{HEX}"'
    ),
    'mako/kde-expressive.conf': (
        rf'\[urgency=critical\]|(?:(?:background|text|border)-color=|progress-color=source ){HEX}'
    ),
    'data/gtksourceview-4/styles/kde-expressive.xml': (
        r'<\?xml version="1\.0" encoding="UTF-8"\?>|</style-scheme>|'
        r'<style-scheme id="kde-expressive" name="KDE Expressive" version="1\.0">|'
        rf'<style name="[a-z:-]+"(?: (?:foreground|background|line-background)="(?:{HEX}|#rgba\(128, 128, 128, 0\.\d\d\))")+(?: bold="true")?/>'
    ),
    'qutebrowser/kde-expressive.colors': (
        rf"c\.colors\.[a-z.]+ = '{HEX}'|c\.(?:hints|colors\.prompts)\.border = '1px solid {HEX}'"
    ),
    'sublime-text/Packages/User/kde-expressive.sublime-color-scheme': (
        r'\{|\},?|\]|"name": "KDE Expressive",|"globals": \{|"rules": \[|'
        rf'"[a-z_]+": "{HEX}",?|\{{"scope": "[a-z., -]+", "foreground": "{HEX}"(?:, "background": "{HEX}")?\}},?'
    ),
    'wezterm/colors/kde-expressive.toml': rf'\[colors(?:\.tab_bar(?:\.(?:active_tab|(?:inactive|new)_tab(?:_hover)?))?)?\]|(?:foreground|background|split|inactive_tab_edge|bg_color|fg_color|cursor_bg|cursor_fg|cursor_border|selection_fg|selection_bg) = "{HEX}"|(?:ansi|brights) = \["{HEX}"(?:, "{HEX}"){{7}}\]',
    'yazi/flavors/kde-expressive.yazi/flavor.toml': (
        r'\[(?:app|mgr|indicator|mode|tabs|status|which|confirm|spot|notify|pick|input|cmp|tasks|help|filetype)\]|'
        rf'rules = \[\{{ url = "\*/", fg = "{HEX}" \}}, \{{ url = "\*", fg = "{HEX}" \}}\]|'
        rf'[a-z_]+ = \{{ fg = "{HEX}"(?:, bg = "{HEX}")? \}}'
    ),
    'ghostty/themes/kde-expressive': rf'(?:(?:foreground|background|cursor-color|selection-foreground|selection-background) = |palette = (?:[0-9]|1[0-5])=){HEX}',
    'foot/kde-expressive.ini': r'\[colors-(?:light|dark)\]|(?:foreground|background|selection-foreground|selection-background|(?:regular|bright)[0-7])=[a-fA-F0-9]{6}',
    'fuzzel/kde-expressive.ini': r'\[colors\]|(?:background|text|message|prompt|placeholder|input|match|counter|selection|selection-text|selection-match|border)=[a-fA-F0-9]{8}',
    'nvim/colors/kde-expressive.vim': (
        r"set background=(?:light|dark)|highlight clear|let g:colors_name = 'kde-expressive'|"
        rf"highlight @?[A-Za-z]+ cterm=(?:NONE|bold|underline) gui=(?:NONE|bold|underline|undercurl) "
        rf"guifg=(?:{HEX}|NONE) guibg=(?:{HEX}|NONE)(?: guisp={HEX})?"
    ),
    'helix/themes/kde-expressive.toml': (
        rf'"[a-z.-]+" = \{{ (?:fg = "{HEX}"|bg = "{HEX}"|fg = "{HEX}", bg = "{HEX}")'
        rf'(?:, modifiers = \["(?:bold|italic|underlined)"\])? \}}|'
        rf'"diagnostic\.[a-z]+" = \{{ underline = \{{ color = "{HEX}", style = "curl" \}} \}}'
    ),
    'tmux/kde-expressive.tmux': (
        r'set -g (?:status|message|window-status-current|mode|pane-border|pane-active-border)-style '
        rf'"fg={HEX},bg={HEX}"|set -gq [a-z-]+-style "fg={HEX},bg={HEX}"|set -gq [a-z-]+-colour "{HEX}"'
    ),
    'zellij/themes/kde-expressive.kdl': (
        r'themes \{|    kde-expressive \{|(?:    )?(?:    )?\}|'
        r'        (?:(?:text|ribbon|table_cell|list|frame)_(?:un)?selected|ribbon_hover|table_title|frame_highlight|exit_code_(?:success|error)) \{|'
        rf'            (?:base|background|emphasis_[0-3]) "{HEX}"'
    ),
    'cava/themes/kde-expressive': rf"\[color\]|gradient = 1|(?:foreground|background|gradient_color_[1-3]) = '{HEX}'",
    'zathura/kde-expressive.zathurarc': rf'set (?:(?:default|statusbar|inputbar|completion|completion-highlight|completion-group|notification|notification-error|notification-warning|index|index-active)-(?:fg|bg)|recolor-(?:dark|light)color) "{HEX}"|set highlight-(?:active-)?color "{HEX}66"',
    'rofi/kde-expressive.rasi': rf'(?:\*|window|inputbar|num-filtered-rows, textbox-num-sep, num-rows, textbox-prompt-colon, case-indicator|prompt|textbox|button(?: selected)?|element (?:normal|alternate|selected)\.(?:normal|urgent|active)) \{{ background-color: {HEX}; text-color: {HEX}; \}}|entry \{{ background-color: {HEX}; text-color: {HEX}; placeholder-color: {HEX}; \}}|window, message, listview, sidebar \{{ border-color: {HEX}; \}}|scrollbar \{{ handle-color: {HEX}; \}}',
}
