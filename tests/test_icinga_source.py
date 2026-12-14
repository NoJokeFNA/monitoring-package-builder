"""Check selection of stable Icinga releases and matching public SRPMs."""

import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from scripts.select_icinga_source import RELEASE_API, download, fetch, select_source, verify


class IcingaSourceTests(unittest.TestCase):
    def test_selects_highest_source_revision_for_exact_upstream_version(self):
        release = {'tag_name': 'v2.17.10', 'draft': False, 'prerelease': False}
        index = '''
            <a href="icinga2-2.17.1-20.fc44.src.rpm">older</a>
            <a href="icinga2-2.17.10-2.fc44.src.rpm">revision two</a>
            <a href="icinga2-2.17.10-10.fc44.src.rpm">revision ten</a>
            <a href="icinga2-2.17.10-20.fc45.src.rpm">other channel</a>
            <a href="https://unexpected.invalid/icinga2-2.17.10-30.fc44.src.rpm">other host</a>
        '''
        self.assertEqual(select_source(release, index, 'fc44'), (
            '2.17.10', '10.fc44', 'icinga2-2.17.10-10.fc44.src.rpm'
        ))

    def test_missing_current_release_does_not_build_an_older_rpm(self):
        release = {'tag_name': 'v2.18.0', 'draft': False, 'prerelease': False}
        index = '<a href="icinga2-2.17.10-10.fc44.src.rpm">older source</a>'
        with self.assertRaisesRegex(ValueError, '2[.]18[.]0'):
            select_source(release, index, 'fc44')

    def test_rejects_prereleases_and_nonrelease_tags(self):
        stable = {'tag_name': 'v2.18.0', 'draft': False, 'prerelease': False}
        for release in (dict(stable, prerelease=True), dict(stable, draft=True),
                        dict(stable, tag_name='v2.18.0-rc.1')):
            with self.subTest(release=release), self.assertRaisesRegex(ValueError, 'stable'):
                select_source(release, '', 'fc44')

    def test_fetch_resolves_the_source_once_and_detects_a_changed_rpm(self):
        release = {'tag_name': 'v2.17.10', 'draft': False, 'prerelease': False}
        filename = 'icinga2-2.17.10-10.fc44.src.rpm'
        source = b'signed source package fixture'
        with tempfile.TemporaryDirectory() as temporary, patch(
            'scripts.select_icinga_source.download',
            side_effect=[json.dumps(release).encode(), f'<a href="{filename}">source</a>'.encode(),
                         source, b'key fixture'],
        ) as request:
            directory = Path(temporary)
            expected = fetch(directory)
            self.assertEqual(expected, hashlib.sha256(source).hexdigest())
            self.assertEqual(request.call_count, 4)
            self.assertEqual(verify(directory, expected), ['2.17.10', '10.fc44', filename])
            (directory / 'source.rpm').write_bytes(b'different source')
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                verify(directory, expected)

    @unittest.skipUnless(shutil.which('git'), 'Git is required to check the release worktree')
    def test_shared_source_artifact_does_not_dirty_the_release_worktree(self):
        ignore_rules = Path(__file__).resolve().parents[1] / '.gitignore'
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            subprocess.run(['git', 'init', '--quiet'], cwd=root, check=True)
            shutil.copyfile(ignore_rules, root / '.gitignore')
            directory = root / 'output' / '.icinga2-source'
            directory.mkdir(parents=True)
            for name in ('source.rpm', 'selection.txt', 'icinga.key'):
                (directory / name).touch()
            status = subprocess.check_output(
                ['git', 'status', '--porcelain', '--untracked-files=all', '--', 'output'],
                cwd=root, text=True,
            )
            self.assertEqual(status, '')

    def test_retries_confirmed_rate_limits_and_transient_http_errors(self):
        for code, headers, delay in ((403, {'Retry-After': '8'}, 8),
                                     (429, {'Retry-After': '12'}, 12), (503, {}, 1)):
            with self.subTest(code=code), patch('scripts.select_icinga_source.build_opener') as opener, \
                    patch('scripts.select_icinga_source.time.sleep') as sleep, patch('sys.stderr', io.StringIO()):
                response = io.BytesIO(b'release')
                response.status = 200
                opener.return_value.open.side_effect = [
                    HTTPError(RELEASE_API, code, '', headers, io.BytesIO()), response,
                ]
                self.assertEqual(download('Icinga latest release', RELEASE_API), b'release')
                sleep.assert_called_once_with(delay)

    def test_fails_without_retry_on_access_denial_or_long_rate_limit(self):
        for headers in ({}, {'X-RateLimit-Remaining': '0', 'X-RateLimit-Reset': '160'}):
            with self.subTest(headers=headers), patch('scripts.select_icinga_source.build_opener') as opener, \
                    patch('scripts.select_icinga_source.time.time', return_value=0), \
                    patch('scripts.select_icinga_source.time.sleep') as sleep:
                opener.return_value.open.side_effect = HTTPError(RELEASE_API, 403, '', headers, io.BytesIO())
                with self.assertRaisesRegex(ValueError, r'latest release \(api\.github\.com\): HTTP 403'):
                    download('Icinga latest release', RELEASE_API)
                self.assertEqual(opener.return_value.open.call_count, 1)
                sleep.assert_not_called()
