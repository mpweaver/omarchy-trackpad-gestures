"""Isolated regression tests; requires Python 3, Bash, jq, Lua and luac.

Run: python -m unittest discover -s tests -v
Desktop commands are stubbed; all configuration writes stay in temporary dirs.
"""
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[1]
DEFAULTS = ['true', 'clickfinger', 'lrm', 'threefinger', 'screenshot', 'false'] + ['none'] * 18


class SecurityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='trackpad-security-')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.config = self.root / 'config'
        self.hypr = self.config / 'hypr'
        self.hypr.mkdir(parents=True)
        self.plugin = self.config / 'omarchy/plugins/user.trackpad-gestures'
        self.plugin.mkdir(parents=True)
        for name in ['manifest.json', 'apply-gestures.sh', 'screenshot-editor.sh', 'uninstall.sh', 'install.sh']:
            shutil.copy(REPO / name, self.plugin / name)
        subprocess.run(['git', 'init', '-q', str(self.plugin)], check=True)
        subprocess.run(['git', '-C', str(self.plugin), 'add', '.'], check=True)
        subprocess.run(['git', '-C', str(self.plugin), '-c', 'user.name=Test',
                        '-c', 'user.email=test@example.invalid', 'commit', '-qm', 'fixture'], check=True)
        self.commit = subprocess.check_output(['git', '-C', str(self.plugin), 'rev-parse', 'HEAD'], text=True).strip()
        subprocess.run(['git', '-C', str(self.plugin), 'checkout', '--detach', '-q', self.commit], check=True)
        self.source_checkout = self.plugin
        self.shell = self.config / 'omarchy/shell.json'
        self.shell.write_text('{"bar":{"layout":{"right":[]}}}\n')
        (self.hypr / 'input.lua').write_text('-- fixture\n')
        self.bin = self.root / 'bin'
        self.bin.mkdir()
        for name in ['hyprctl', 'omarchy-shell']:
            p = self.bin / name
            p.write_text('#!/bin/sh\nexit 0\n')
            p.chmod(0o755)
        self.env = dict(os.environ, HOME=str(self.root / 'home'),
                        XDG_CONFIG_HOME=str(self.config),
                        PATH=str(self.bin) + ':/usr/bin:/bin')
        self.output = self.hypr / 'gestures-generated.lua'

    def run_script(self, name, args=(), env=None):
        script = self.source_checkout / name if name == 'install.sh' else REPO / name
        if name == 'install.sh':
            args = ['--commit', self.commit, *args]
        return subprocess.run(['bash', str(script), *args],
                              env=env or self.env, capture_output=True, text=True,
                              umask=0o022, timeout=10)

    def assert_ok(self, result):
        self.assertEqual(result.returncode, 0, result.stderr)

    def assert_clean(self):
        self.assertEqual(list(self.hypr.glob('*.tmp.*')), [])
        self.assertEqual(list(self.shell.parent.glob('*.tmp.trackpad-gestures.*')), [])

    def test_shell_config_permissions_preserved(self):
        for script in ['install.sh', 'uninstall.sh']:
            for mode in [0o600, 0o640]:
                with self.subTest(script=script, mode=oct(mode)):
                    self.shell.chmod(mode)
                    self.assert_ok(self.run_script(script))
                    self.assertEqual(stat.S_IMODE(self.shell.stat().st_mode), mode)
                    self.assert_clean()

    def test_generated_permissions(self):
        self.assert_ok(self.run_script('apply-gestures.sh', DEFAULTS))
        self.assertEqual(stat.S_IMODE(self.output.stat().st_mode), 0o600)
        self.output.chmod(0o640)
        self.assert_ok(self.run_script('apply-gestures.sh', DEFAULTS))
        self.assertEqual(stat.S_IMODE(self.output.stat().st_mode), 0o640)
        self.assert_clean()

    def test_predictable_symlinks_not_followed(self):
        sentinel = self.root / 'sentinel'
        sentinel.write_text('untouched')
        for script, old_tmp, args in [
            ('apply-gestures.sh', Path(str(self.output) + '.tmp'), DEFAULTS),
            ('install.sh', Path(str(self.shell) + '.tmp.trackpad-gestures'), []),
            ('uninstall.sh', Path(str(self.shell) + '.tmp.trackpad-gestures'), []),
        ]:
            with self.subTest(script=script):
                old_tmp.unlink(missing_ok=True)
                old_tmp.symlink_to(sentinel)
                self.assert_ok(self.run_script(script, args))
                self.assertEqual(sentinel.read_text(), 'untouched')
                self.assertFalse(self.output.is_symlink())
                self.assertFalse(self.shell.is_symlink())

    def test_generated_destination_symlink_replaced(self):
        sentinel = self.root / 'sentinel'
        sentinel.write_text('untouched')
        self.output.symlink_to(sentinel)
        self.assert_ok(self.run_script('apply-gestures.sh', DEFAULTS))
        self.assertEqual(sentinel.read_text(), 'untouched')
        self.assertFalse(self.output.is_symlink())
        self.assert_clean()

    def test_invalid_settings_preserve_output_and_clean_temp(self):
        self.output.write_text('-- preserved\n')
        for index in list(range(6)) + list(range(10, 24)):
            with self.subTest(index=index):
                args = DEFAULTS.copy()
                args[index] = '$(touch INJECTION); "\\\n'
                self.assertEqual(self.run_script('apply-gestures.sh', args).returncode, 2)
                self.assertEqual(self.output.read_text(), '-- preserved\n')
                self.assert_clean()
        self.assertFalse((self.root / 'INJECTION').exists())

    def test_jq_failure_preserves_config_and_cleans_temp(self):
        self.shell.write_text('{broken json')
        self.shell.chmod(0o600)
        for script in ['install.sh', 'uninstall.sh']:
            with self.subTest(script=script):
                self.assertNotEqual(self.run_script(script).returncode, 0)
                self.assertEqual(self.shell.read_text(), '{broken json')
                self.assertEqual(stat.S_IMODE(self.shell.stat().st_mode), 0o600)
                self.assert_clean()

    def test_all_actions_generate_valid_lua(self):
        for action in 'none workspace relative_workspace move resize special close fullscreen maximize float tile cursor_zoom scroll_move focus'.split():
            with self.subTest(action=action):
                args = DEFAULTS[:6] + [action] * 18
                self.assert_ok(self.run_script('apply-gestures.sh', args))
                self.assert_ok(subprocess.run(['luac', '-p', str(self.output)], capture_output=True, text=True))

    def test_editor_path_round_trip_through_lua_and_shell(self):
        # These bytes must remain literal, through both interpreters.
        odd = 'space \' " \\ $(touch INJECTION) `touch INJECTION`\nnext'
        for use_xdg in [False, True]:
            with self.subTest(use_xdg=use_xdg):
                home = self.root / ('home-' + odd)
                config = self.root / ('xdg-' + odd) if use_xdg else home / '.config'
                (config / 'hypr').mkdir(parents=True, exist_ok=True)
                helper = config / 'omarchy/plugins/user.trackpad-gestures/screenshot-editor.sh'
                helper.parent.mkdir(parents=True, exist_ok=True)
                helper.write_text('#!/bin/sh\nprintf "%s" "$0"\n')
                helper.chmod(0o755)
                env = dict(self.env, HOME=str(home))
                env.pop('XDG_CONFIG_HOME', None)
                if use_xdg:
                    env['XDG_CONFIG_HOME'] = str(config)
                args = DEFAULTS.copy()
                args[5] = 'true'
                self.assert_ok(self.run_script('apply-gestures.sh', args, env))
                generated = config / 'hypr/gestures-generated.lua'
                lua = 'hl={config=function() end}; o={bind=function(_,_,cmd) io.write(cmd) end}; dofile(arg[1])'
                harness = self.root / 'read-binding.lua'
                harness.write_text(lua)
                result = subprocess.run(['lua', str(harness), str(generated)], env=env,
                                        capture_output=True, text=True, cwd=self.root)
                self.assert_ok(result)
                command = subprocess.run(['/bin/sh', '-c', result.stdout], env=env,
                                         capture_output=True, text=True, cwd=self.root)
                self.assert_ok(command)
                self.assertEqual(command.stdout, str(helper))
                self.assertFalse((self.root / 'INJECTION').exists())

    def prepare_bootstrap(self):
        # Mirror the plugin manager's standard HOME/.config destination.
        home = self.root / 'bootstrap-home'
        home.mkdir()
        shutil.move(self.config, home / '.config')
        self.config = home / '.config'
        self.hypr = self.config / 'hypr'
        self.shell = self.config / 'omarchy/shell.json'
        self.plugin = self.config / 'omarchy/plugins/user.trackpad-gestures'
        self.output = self.hypr / 'gestures-generated.lua'
        source = self.root / 'download-source'
        shutil.move(self.plugin, source)
        self.source_checkout = source
        self.env['HOME'] = str(home)
        self.env.pop('XDG_CONFIG_HOME', None)
        self.env['TRACKPAD_TEST_SOURCE'] = str(source)
        self.env['TRACKPAD_TEST_LOG'] = str(self.root / 'plugin-add.log')
        manager = self.bin / 'omarchy'
        manager.write_text('''#!/bin/bash
set -eu
printf '%s\n' "$*" >> "$TRACKPAD_TEST_LOG"
[[ ${TRACKPAD_TEST_FAIL:-0} == 0 ]] || exit 23
git clone -q -- "$3" "$HOME/.config/omarchy/plugins/user.trackpad-gestures"
''')
        manager.chmod(0o755)
        return source

    def test_pinned_bootstrap_and_repeat_install(self):
        source = self.prepare_bootstrap()
        for _ in range(2):
            self.assert_ok(self.run_script('install.sh'))
        actual = subprocess.check_output(['git', '-C', str(self.plugin), 'rev-parse', 'HEAD'], text=True).strip()
        self.assertEqual(actual, self.commit)
        self.assertEqual((self.root / 'plugin-add.log').read_text().splitlines(),
                         ['plugin add ' + str(source) + ' --yes'])
        self.assertEqual((self.hypr / 'input.lua').read_text().count('-- user.trackpad-gestures:start'), 1)
        import json
        self.assertEqual(json.loads(self.shell.read_text())['bar']['layout']['right'],
                         [{'id': 'user.trackpad-gestures'}])
        self.assert_clean()

    def test_source_on_branch_is_rejected_before_plugin_add(self):
        source = self.prepare_bootstrap()
        subprocess.run(['git', '-C', str(source), 'checkout', '-qb', 'mutable'], check=True)
        result = self.run_script('install.sh')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Detach the reviewed checkout', result.stderr)
        self.assertFalse((self.root / 'plugin-add.log').exists())
        self.assertFalse(list(self.config.rglob('*.bak.*')))

    def test_standalone_installer_is_rejected(self):
        standalone = self.root / 'downloaded-install.sh'
        shutil.copy(REPO / 'install.sh', standalone)
        result = subprocess.run(['bash', str(standalone), '--commit', self.commit],
                                env=self.env, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('standalone downloads are unsupported', result.stderr)
        self.assertFalse(list(self.config.rglob('*.bak.*')))

    def test_mutable_or_missing_revision_is_rejected(self):
        for args in [[], ['--commit', 'main'], ['--commit', self.commit[:12]], ['--commit', 'f' * 40]]:
            result = subprocess.run(['bash', str(self.source_checkout / 'install.sh'), *args],
                                    env=self.env, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(list(self.config.rglob('*.bak.*')))

    def test_mismatched_existing_checkout_is_rejected(self):
        source = self.root / 'reviewed-source'
        shutil.copytree(self.plugin, source)
        self.source_checkout = source
        (self.plugin / 'new-file').write_text('different revision')
        subprocess.run(['git', '-C', str(self.plugin), 'add', '.'], check=True)
        subprocess.run(['git', '-C', str(self.plugin), '-c', 'user.name=Test',
                        '-c', 'user.email=test@example.invalid', 'commit', '-qm', 'new revision'], check=True)
        self.assertNotEqual(self.run_script('install.sh').returncode, 0)
        self.assertFalse(list(self.config.rglob('*.bak.*')))

    def test_bootstrap_download_failure_leaves_config_untouched(self):
        self.prepare_bootstrap()
        original = self.shell.read_bytes(), (self.hypr / 'input.lua').read_bytes()
        self.env['TRACKPAD_TEST_FAIL'] = '1'
        self.assertEqual(self.run_script('install.sh').returncode, 23)
        self.assertEqual(original, (self.shell.read_bytes(), (self.hypr / 'input.lua').read_bytes()))
        self.assertFalse(list(self.config.rglob('*.bak.*')))
        self.assert_clean()

    def test_incomplete_download_leaves_config_untouched(self):
        source = self.prepare_bootstrap()
        (source / 'screenshot-editor.sh').unlink()
        original = self.shell.read_bytes(), (self.hypr / 'input.lua').read_bytes()
        self.assertNotEqual(self.run_script('install.sh').returncode, 0)
        self.assertEqual(original, (self.shell.read_bytes(), (self.hypr / 'input.lua').read_bytes()))
        self.assertFalse(list(self.config.rglob('*.bak.*')))

    def test_wrong_manifest_leaves_config_untouched(self):
        (self.plugin / 'manifest.json').write_text('{"id":"another.plugin"}')
        original = self.shell.read_bytes(), (self.hypr / 'input.lua').read_bytes()
        self.assertNotEqual(self.run_script('install.sh').returncode, 0)
        self.assertEqual(original, (self.shell.read_bytes(), (self.hypr / 'input.lua').read_bytes()))

    def test_custom_config_bootstrap_fails_before_download(self):
        source = self.root / 'reviewed-source'
        shutil.move(self.plugin, source)
        self.source_checkout = source
        original = self.shell.read_bytes(), (self.hypr / 'input.lua').read_bytes()
        result = self.run_script('install.sh')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Automatic download requires', result.stderr)
        self.assertEqual(original, (self.shell.read_bytes(), (self.hypr / 'input.lua').read_bytes()))



if __name__ == '__main__':
    unittest.main()
