"""Check selection of stable Icinga releases and matching public SRPMs."""

import unittest

from scripts.select_icinga_source import select_source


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
