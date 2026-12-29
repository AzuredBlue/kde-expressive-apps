"""Regression cases for losing edits during removal or interruption."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import catalog
import live
import manage
from overrides import Hidden
from settings import edit


class Edits(unittest.TestCase):
    def test_roundtrip(self):
        for method, key, value, text in [
            ('json', 'theme', 'KDE Expressive', '{\n// mine\n"theme": {"dark":"a", "light":"b"},\n}'),
            ('json', 'theme', 'KDE Expressive', '{ /* theme */ "url":"https://example.org" }'),
            ('nested', 'defaultSettings.customThemesPath', 'themes', '{"other": 1}'),
            ('include', 'include', 'theme.conf', '# comment\r\nfont_size 12'),
            ('ini', 'General.ApplicationTheme', 'KDEExpressive', '[General]\nApplicationTheme = dark ; hello\n[Other]\nx=1\n'),
            ('ini', 'color_theme', '"kde-expressive"', '# theme\ncolor_theme = "old theme"\n'),
            ('toml', 'general.import', 'theme.toml', '[general]\nimport = ["fonts"] # hello\n'),
            ('toml', 'general.import', 'theme.toml', '[general]\nlive_config_reload = true\n'),
        ]:
            with self.subTest(method=method, text=text):
                spec = dict(method=method, key=key, value=value)
                new, undo = edit(text, spec)
                self.assertNotEqual(text, new)
                self.assertEqual(edit(new, spec, undo)[0], text)

    def test_wezterm_watch(self):
        spec = dict(method='preset', key='wezterm', value='theme')
        for original in ('', 'local config = {}\nreturn config', 'config.color_scheme = "Old" -- mine\r\nreturn config\r\n'):
            new, undo = edit(original, spec)
            self.assertEqual(new.count('add_to_config_reload_watch_list'), 1)
            self.assertEqual(edit(new, spec, undo)[0], original)
        changed = new.replace('"kde-expressive"', '"Another"')
        self.assertEqual(edit(changed, spec, undo)[0], original.replace('"Old"', '"Another"'))
        old = 'return { color_scheme = "kde-expressive" }\n'
        self.assertEqual(edit(old, spec, dict(standalone=True))[0], '')

    def test_multiline_imports(self):
        spec = dict(method='toml', key='general.import', value='kde-expressive.toml')
        for section in ('', '[general]\n'):
            for comma in ('', ','):
                text = section + ('import = [\n  # "disabled.toml",\n  "other.toml"' + comma +
                                  ' # keep this\n]\n[window]\nopacity = 0.9\n')
                new, undo = edit(text, spec)
                self.assertIn('  # "disabled.toml",', new)
                self.assertIn('  "other.toml", # keep this\n  "kde-expressive.toml",\n]', new)
                self.assertEqual(edit(new, spec, undo)[0], text)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.enterContext(patch.object(Path, 'home', return_value=self.root))
        self.folder = catalog.HERE / 'apps/zed'
        self.app = catalog.read_app(self.folder)
        self.file = self.root / 'zed/settings.json'
        self.file.parent.mkdir()
        self.enterContext(patch.dict(catalog.ROOTS, config=self.root, data=self.root/'data'))
        self.enterContext(patch.object(catalog, 'CONFIG', self.root))
        self.enterContext(patch.object(catalog, 'processes', return_value=()))
        self.enterContext(patch('live.reload'))  # never reach the apps on this computer
        self.enterContext(patch.object(manage, 'JOURNALS', self.root / 'journal'))
        self.enterContext(patch.object(manage, 'render', return_value='{"accent":"#112233"}'))

    def enable(self):
        manage.update(self.folder, self.app, '', setup=True)

    def disable(self):
        manage.disable(self.folder, manage.load(self.folder))

    def test_missing_and_later_edit(self):
        self.enable()
        self.disable()
        self.assertFalse(self.file.exists())
        self.enable()
        self.file.write_text('{"other":1,"theme":"My choice"}')
        manage.update(self.folder, self.app, '')
        self.disable()
        self.assertEqual(json.loads(self.file.read_text()), {'other': 1, 'theme': 'My choice'})

    def test_new_key_followed_by_another(self):
        self.enable()
        self.file.write_text(self.file.read_text()[:-1] + ', "font": 15}')
        self.disable()
        self.assertEqual(json.loads(self.file.read_text()), {'font': 15})

    def test_link_permissions_and_unrelated_change(self):
        real = self.root / 'real'
        real.write_text('{// keep\n"theme":"before", "font":12}')
        real.chmod(0o640)
        self.file.symlink_to(real)
        self.enable()
        real.write_text(real.read_text().replace('12', '14'))
        self.disable()
        self.assertTrue(self.file.is_symlink())
        self.assertEqual(real.stat().st_mode & 0o777, 0o640)
        self.assertEqual(real.read_text(), '{// keep\n"theme":"before", "font":14}')

    def test_interruption_after_settings(self):
        write = manage.write

        def interrupt(file, text, **kwargs):
            if file == manage.journal(self.folder) and json.loads(text)['phase'] == 'active':
                raise InterruptedError()
            write(file, text, **kwargs)

        with patch.object(manage, 'write', interrupt), self.assertRaises(InterruptedError):
            self.enable()
        self.assertTrue(self.file.exists())
        self.enable()
        self.disable()
        self.assertFalse(self.file.exists())

    def test_unsafe(self):
        for name in ['config/../outside', '/tmp/shared', 'data//bad']:
            with self.assertRaises(ValueError):
                catalog.path(name)
        self.file.write_text('{ "theme":')
        with self.assertRaises(ValueError):
            self.enable()
        self.assertIsNone(manage.load(self.folder))

    @patch('accents.apply', lambda *args: None)
    def test_all_methods_on_off_on(self):
        for folder in (catalog.HERE / 'apps').iterdir():
            with self.subTest(app=folder.name):
                app = catalog.read_app(folder)
                output = catalog.path(app['output'])
                for _ in range(2):
                    manage.update(folder, app, '', setup=True)
                    self.assertTrue(output.exists())
                    for spec in app.get('settings', []):
                        self.assertTrue(catalog.path(spec['file']).exists())
                    manage.disable(folder, manage.load(folder))
                    self.assertFalse(output.exists())
                    for spec in app.get('settings', []):
                        self.assertFalse(catalog.path(spec['file']).exists())

    def test_existing_app_files(self):
        cases = {
            'vim': ('.vim/vimrc', 'set number\nset termguicolors\ncolorscheme desert\n'),
            'dunst': ('dunst/dunstrc', '[global]\n    width = 320\n[urgency_low]\n    background = "#222222"  # mine\n    timeout = 4\n'),
            'mako': ('mako/config', '# mine\r\nwidth=360\r\nbackground-color=#223344\r\n\r\n[app-name=Calendar]\r\ntext-color=#ffffff\r\non-button-left=dismiss'),
            'meld': ('data/gtksourceview-4/styles/mine.xml', '<style-scheme id="mine" name="Mine" version="1.0"/>\n'),
            'sublime-text': ('sublime-text/Packages/User/Preferences.sublime-settings', '// mine\n{\n\t"font_size": 11, // big\n\t"color_scheme": "Mariana.sublime-color-scheme",\n}\n'),
            'qutebrowser': ('qutebrowser/config.py', "config.load_autoconfig()\nc.colors.hints.bg = 'white'\n"),
            'ghostwriter': ('kde.org/ghostwriter.conf', '[Style]\ndarkModeEnabled=false\ntheme=Plainstraction\n'),
            'television': ('television/config.toml', '# mine\n[ui]\nui_scale = 90\ntheme = "nord-dark"\n'),
            'clipse': ('clipse/config.json', '{\n    "maxHistory": 50,\n    "themeFile": "custom_theme.json",\n    "tempDir": "tmp_files"\n}'),
            'obs': ('obs-studio/user.ini', '[General]\nFirstRun=false\n[Appearance]\nTheme=com.obsproject.Yami.Grey\nDensity=2\n'),
            'vesktop': ('vesktop/settings/settings.json', '{"enabledThemes":["personal.css"]}\n'),
            'vencord': ('Vencord/settings/settings.json', '{"enabledThemes":["personal.css"]}\n'),
        }
        for key, (name, original) in cases.items():
            with self.subTest(key=key):
                folder = catalog.HERE / 'apps' / key
                file = self.root / name
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(original.encode())
                for _ in range(2):
                    manage.update(folder, catalog.read_app(folder), '', setup=True)
                    if key == 'obs':
                        self.assertIn('Theme=org.kdeexpressive.Yami', file.read_text())
                    if key == 'mako':  # after the general options, before the first section
                        lines = file.read_text().splitlines()
                        self.assertEqual(lines[4:6], [f"include={self.root / 'mako/kde-expressive.conf'}", '[app-name=Calendar]'])
                    manage.disable(folder, manage.load(folder))
                    self.assertEqual(file.read_bytes(), original.encode())

    def test_dunst_needs_its_own_config(self):
        # Dunst ignores ~/.config/dunst/dunstrc.d when it falls back to /etc/dunst/dunstrc.
        app = catalog.read_app(catalog.HERE / 'apps/dunst')
        (self.root / 'dunst/dunstrc.d').mkdir(parents=True)
        self.assertFalse(catalog.detected(app))
        (self.root / 'dunst/dunstrc').touch()
        self.assertTrue(catalog.detected(app))

    def test_conflict_and_running(self):
        with patch.object(manage, 'running', return_value=True), self.assertRaises(ValueError):
            self.enable()
        self.assertFalse(self.file.exists())
        output = catalog.path(self.app['output'])
        output.parent.mkdir()
        output.write_text('private')
        with self.assertRaises(ValueError):
            self.enable()
        self.assertEqual(output.read_text(), 'private')
        self.assertFalse(self.file.exists())

    def test_tana_override_while_waiting(self):
        folder = catalog.HERE / 'apps/tana'
        app = catalog.read_app(folder)
        file = self.root / 'tana/user.json'
        file.parent.mkdir()
        file.write_text('{"settings":{"theme_seed":1}}')
        os.utime(file, ns=(123456000, 987654000))
        with patch('accents.CONFIG', self.root), patch.dict('os.environ', XDG_CACHE_HOME=str(self.root)), \
                patch('accents.running', return_value=False) as busy:
            manage.update(folder, app, '', setup=True)
            self.assertEqual((file.stat().st_atime_ns, file.stat().st_mtime_ns), (123456000, 987654000))
            self.assertEqual(json.loads(file.read_text())['settings']['theme_seed'], 0x112233)
            busy.return_value = True
            with patch('builtins.print') as report:
                manage.update(folder, app, '')
            report.assert_called_once_with('tana: close tana first. Will retry.')
            self.assertTrue(manage.load(folder)['retry'])
            chosen = '{"settings":{"theme_seed":2}}'
            file.write_text(chosen)
            busy.return_value = False
            manage.update(folder, app, '')
            manage.disable(folder, manage.load(folder))
            self.assertEqual(file.read_text(), chosen)

    @patch('accents.request')
    def test_partial_kisetsu_updates(self, request):
        folder = catalog.HERE / 'apps/kisetsu'
        request.return_value = {'accent_color': '#eeeeee', 'volume': 50}
        manage.update(folder, catalog.read_app(folder), '', setup=True)
        self.assertEqual(json.loads(request.call_args.args[0]), {'accent_color': '#112233'})
        request.return_value['accent_color'] = '#112233'
        manage.disable(folder, manage.load(folder))
        self.assertEqual(json.loads(request.call_args.args[0]), {'accent_color': '#eeeeee'})

    def test_tana_cached_shelf(self):
        folder = catalog.HERE / 'apps/tana'
        profile = self.root / 'tana'
        profile.mkdir()
        original = '{"cards":[],"settings":{"theme_seed":17,"scale":2},"version":1}'
        boot = profile / 'boot.json'
        boot.write_text(original)
        (profile / 'user.json').write_text('{"settings":{"theme_seed":17}}')
        with patch('accents.CONFIG', self.root), patch.dict('os.environ', XDG_CACHE_HOME=str(self.root)), \
                patch('accents.running', return_value=False):
            manage.update(folder, catalog.read_app(folder), '', setup=True)
            data = json.loads(boot.read_text())
            self.assertEqual(data['settings']['theme_seed'], 0x112233)
            self.assertNotIn('theme_seed', data)
            manage.disable(folder, manage.load(folder))
            self.assertEqual(boot.read_text(), original)

    def test_reload_only_after_a_change(self):
        for text, count in (('one', 1), ('one', 1), ('two', 2)):
            manage.render.return_value = text
            manage.update(self.folder, self.app, '', setup=True)
            self.assertEqual(live.reload.call_count, count)
            self.assertEqual(catalog.path(self.app['output']).read_text(), text)

    def test_editor_registration(self):
        folder = catalog.HERE / 'apps/codium'
        app = catalog.read_app(folder)
        manage.update(folder, app, '', setup=True)
        with patch('live.register', side_effect=[False, True]) as add, patch('live.unregister') as remove:
            self.assertFalse(manage.register(folder, app))
            self.assertTrue(manage.register(folder, app))
            self.assertTrue(manage.register(folder, app))
            self.assertEqual(add.call_count, 2)
            manage.disable(folder, manage.load(folder))
            remove.assert_called_once_with('codium')

    def test_opencode_keeps_other_settings(self):
        folder = catalog.HERE / 'apps/opencode'
        app = catalog.read_app(folder)
        file = self.root / 'opencode/cli.json'
        file.parent.mkdir()
        self.enterContext(patch.dict('os.environ', XDG_STATE_HOME=str(self.root / 'state')))
        full = '{\n  // mine\n  "theme": {\n    "name": "osaka-jade",\n    "mode": "dark"\n  },\n  "mouse": true,\n}\n'
        for text in (full, '{\n  "theme": {"mode": "light"}\n}', '{\n  "mouse": true\n}', '{}', None):
            with self.subTest(text):
                file.unlink(missing_ok=True)
                if text:
                    file.write_text(text)
                manage.update(folder, app, '', setup=True)
                self.assertIn('"kde-expressive"', file.read_text())
                manage.update(folder, app, '', setup=True)  # a second run changes nothing
                changed = file.read_text().replace('true', 'false')
                file.write_text(changed)
                manage.disable(folder, manage.load(folder))
                self.assertEqual(file.read_text() if file.exists() else None, text and text.replace('true', 'false'))
        for old in (file.with_name('tui.json'), self.root / 'state/opencode/kv.json'):
            old.parent.mkdir(parents=True, exist_ok=True)
            old.write_text('{}')
            with self.assertRaisesRegex(ValueError, 'OpenCode 2'):
                manage.update(folder, app, '', setup=True)
            self.assertFalse(file.exists())
            old.unlink()

    def test_opencode_from_the_first_version(self):
        folder = catalog.HERE / 'apps/opencode'
        app = catalog.read_app(folder)
        tui = self.root / 'opencode/tui.json'
        cli = tui.with_name('cli.json')
        tui.parent.mkdir()
        spec = dict(method='json', file='config/opencode/tui.json', key='theme', value='kde-expressive')
        output = catalog.path(app['output'])
        ours, jade = '{"theme":{"name":"kde-expressive"},"mouse":true}', '{"theme":{"name":"osaka-jade"},"mouse":true}'

        def first(text, settings):
            tui.write_text(edit(text, spec)[0])
            record = dict(spec=spec, target=str(tui), undo=edit(text, spec)[1], existed=True)
            output.parent.mkdir(exist_ok=True)
            output.write_text('{}')
            manage.write(manage.journal(folder), json.dumps(dict(
                phase='active', output=app['output'], directories=[], close=['opencode'], edits=[record],
                hash=manage.digest('{}'))))
            cli.unlink(missing_ok=True)
            if settings:
                cli.write_text(settings)

        for text, settings, after in (('{"theme":"nord"}', ours, '{"theme":{"name":"nord"},"mouse":true}'),
                                      ('{"other":1}', ours, '{"mouse":true}'),
                                      ('{"theme":"nord"}', jade, jade)):
            for again in (False, True):
                with self.subTest(text=text, settings=settings, again=again):
                    first(text, settings)
                    manage.update(folder, app, '')
                    self.assertEqual(cli.read_text(), settings)
                    if again:
                        manage.update(folder, app, '', setup=True)
                        self.assertEqual(tui.read_text(), text)
                        self.assertEqual(json.loads(cli.read_text())['theme'], {'name': 'kde-expressive'})
                    with patch('manage.running', lambda state: bool(state.get('close'))):
                        manage.disable(folder, manage.load(folder))
                    self.assertEqual((tui.read_text(), cli.read_text()), (text, after))
        # Without cli.json this is still version 1. Nothing to move yet.
        first('{"theme":"nord"}', None)
        manage.update(folder, app, '', setup=True)
        self.assertEqual(json.loads(tui.read_text())['theme'], 'kde-expressive')
        self.assertFalse(cli.exists())

    def test_settings_that_hide_a_theme(self):
        (self.root / 'own.conf').write_text('; mine\nbackground = #ff0000\n[colors-dark]\nbackground=ff0000\n')
        (self.root / 'theme.conf').write_text('theme = Nord\n')
        (self.root / 'keys.conf').write_text('font-size = 12\n[key-bindings]\nnoop=none\n')
        (self.root / 'loop.conf').write_text(f'config-file = "{self.root}/loop.conf"\ninclude={self.root}/loop.conf\n')
        cases = {
            'alacritty': (['[colors.primary]\nbackground="#ff0000"', 'colors.normal = {red="#ff0000"}'], 'colors.',
                          ['# [colors.primary]', '[colors]\ntransparent_background_colors=true',
                           '[colors.footer_bar]\nbackground="#ff0000"']),
            'codium': (['{"window.autoDetectColorScheme": true}'], 'autoDetectColorScheme',
                       ['{// "window.autoDetectColorScheme": true\n}', '{"window.autoDetectColorScheme": false}',
                        '{"window.autoDetectHighContrast": true}']),
            'foot': (['[colors-dark]\nbackground=ff0000', '[colors-light]\nregular1=ffee11',
                      f'include={self.root}/own.conf'], 'background|regular1',
                     ['[colors-dark]\n# background=ff0000', f'include={self.root}/keys.conf',
                      f'# include={self.root}/own.conf', f'include={self.root}/loop.conf']),
            'fuzzel': (['[colors]\nbackground=ff0000ff'], 'background', ['[border]\nwidth=1']),
            'ghostty': (['background = #ff0000', 'config-file = ?"../own.conf"', 'config-file = ../theme.conf'],
                        r'(background|theme) \(line [12]\)',
                        ['background-opacity = 0.9', 'config-file = ../keys.conf', 'config-file = ?../missing.conf',
                         '# background = #ff0000', 'theme = Nord', 'config-file = ../loop.conf']),
            'helix': (['theme = {dark = "a", light = "b"}', '[theme]\ndark = "a"\nlight = "b"'], 'dark and a light',
                      ['theme = "nord"', '# theme = {dark = "a", light = "b"}']),
            'wezterm': (['local config = {}\nconfig.colors = {background = "red"}\nreturn config'],
                        r'config.colors \(line 2\)',
                        ['local config = {}\n-- config.colors = {}\nconfig.color_schemes = {}\nreturn config',
                         '--[[\nconfig.colors = {}\n]]\nlocal config = {}\nreturn config']),
            'zellij': (['theme_dark "a"\ntheme_light "b"'], 'theme_dark and theme_light',
                       ['theme_dark "a"', '// theme_dark "a"\n// theme_light "b"']),
        }
        cases['vscode'] = cases['codium']
        for name, (hiding, message, harmless) in cases.items():
            folder = catalog.HERE / 'apps' / name
            app = catalog.read_app(folder)
            file = catalog.path(app['settings'][0]['file'], settings=True)
            file.parent.mkdir(parents=True, exist_ok=True)
            for text in hiding:
                with self.subTest(app=name, hiding=text):
                    file.write_text(text)
                    with self.assertRaisesRegex(Hidden, message):
                        manage.update(folder, app, '', setup=True)
                    self.assertEqual(file.read_text(), text)
                    self.assertFalse(catalog.path(app['output']).exists() or manage.load(folder))
            for text in harmless:
                with self.subTest(app=name, harmless=text):
                    file.write_text(text)
                    manage.update(folder, app, '', setup=True)
                    file.write_text(file.read_text() + '\n')
                    # Already on: a setting added later never blocks a rerun or turning off.
                    with patch('manage.check_overrides', side_effect=Hidden('x', 'y')):
                        manage.update(folder, app, '', setup=True)
                        manage.disable(folder, manage.load(folder))
                    self.assertEqual(file.read_text().rstrip(), text)

    def test_kitty_theme_files_hide_the_theme(self):
        folder = catalog.HERE / 'apps/kitty'
        app = catalog.read_app(folder)
        file = self.root / 'kitty/kitty.conf'
        file.parent.mkdir()
        file.write_text('include current-theme.conf\n')
        file.with_name('dark-theme.conf').touch()  # not a file kitty loads by itself
        auto = file.with_name('light-theme.auto.conf')
        manage.update(folder, app, '', setup=True)
        auto.touch()
        manage.update(folder, app, '', setup=True)
        manage.disable(folder, manage.load(folder))
        self.assertEqual(file.read_text(), 'include current-theme.conf\n')
        with self.assertRaisesRegex(Hidden, 'light-theme.auto.conf'):
            manage.update(folder, app, '', setup=True)
        self.assertEqual(sorted(p.name for p in file.parent.iterdir()),
                         ['dark-theme.conf', 'kitty.conf', 'light-theme.auto.conf'])

    def test_cava_theme_takes_precedence(self):
        spec = dict(method='preset', key='cava', value='kde-expressive')
        original = "[color]\n; previous palette\ntheme = 'none'\nbackground = '#ff0000'\n"
        active, undo = edit(original, spec)
        self.assertEqual(active, original.replace("'none'", "'kde-expressive'"))
        self.assertEqual(edit(active, spec, undo)[0], original)
