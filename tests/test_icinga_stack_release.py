import contextlib
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from nrpe_cli.icinga_release import ICINGA_ARCHIVES, ORACLE9_STACK_TARGET
from scripts.prepare_icinga_stack_release import prepare


class IcingaBuildMatrixTests(unittest.TestCase):
    def test_matrix_has_one_row_for_every_platform_outside_the_ol9_stack_job(self):
        output = subprocess.check_output(
            [sys.executable, '-m', 'nrpe_cli.icinga_release'], cwd=Path(__file__).resolve().parents[1],
        )
        self.assertEqual(len(output.splitlines()), 1)
        rows = json.loads(output)['include']
        self.assertCountEqual([row['target'] for row in rows], ICINGA_ARCHIVES.keys() - {ORACLE9_STACK_TARGET})
        self.assertEqual(next(row for row in rows if row['target'] == 'icinga-stack-rocky10'), {
            'target': 'icinga-stack-rocky10', 'distro': 'rocky', 'image': 'rockylinux/rockylinux', 'major': '10',
        })


class IcingaStackReleaseTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.source = Path(temp.name) / 'packages'
        self.destination = Path(temp.name) / 'release'
        for package, arch in {
            'icinga2': 'x86_64',
            'icingadb': 'x86_64',
            'icingaweb2': 'noarch',
            'icingadb-web': 'noarch',
            'icinga-php-library': 'noarch',
            'icinga-php-thirdparty': 'noarch',
            'icinga-php-legacy': 'noarch',
            'icinga-l10n': 'noarch',
            'icinga-stack': 'noarch',
        }.items():
            self.write(f'{package}-1.0-1.nrpecustom.el9.{arch}.rpm')
            self.write(f'{package}-1.0-1.nrpecustom.el9.src.rpm')
            self.write(f'licenses/{package}/LICENSE')
        self.write('icinga2-source-manifest.txt')
        self.write('source-manifest.txt')
        self.checksum_files()

    def write(self, name):
        path = self.source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(name, encoding='ascii')

    def checksum_files(self):
        files = sorted(path for path in self.source.rglob('*') if path.is_file() and path.name != 'SHA256SUMS')
        (self.source / 'SHA256SUMS').write_text(''.join(
            f'{sha256(path.read_bytes()).hexdigest()}  {path.relative_to(self.source).as_posix()}\n'
            for path in files
        ), encoding='ascii')

    def test_release_contains_complete_checked_bundle_and_commit_evidence(self):
        with contextlib.redirect_stdout(io.StringIO()):
            prepare(self.source, self.destination, 'a' * 40)
        archive = self.destination / 'icinga-stack-ol9-x86_64.zip'
        with ZipFile(archive) as release:
            self.assertEqual(len(release.namelist()), 30)
            self.assertIn('icinga-stack-oraclelinux9/icinga-stack-1.0-1.nrpecustom.el9.src.rpm',
                          release.namelist())
            self.assertIn('icinga-stack-oraclelinux9/licenses/icingadb/LICENSE', release.namelist())
            self.assertEqual(release.read('icinga-stack-oraclelinux9/SHA256SUMS'),
                             (self.source / 'SHA256SUMS').read_bytes())
        report = json.loads((self.destination / 'verification.json').read_text(encoding='ascii'))
        self.assertEqual(report['commit'], 'a' * 40)
        self.assertIn(f'{sha256(archive.read_bytes()).hexdigest()}  {archive.name}',
                      (self.destination / 'SHA256SUMS').read_text(encoding='ascii'))

    def test_rejects_an_incomplete_source_set_even_with_updated_checksums(self):
        (self.source / 'icingadb-1.0-1.nrpecustom.el9.src.rpm').unlink()
        self.checksum_files()
        with self.assertRaisesRegex(ValueError, 'matching pairs'):
            prepare(self.source, self.destination, 'a' * 40)
        self.assertFalse(self.destination.exists())

    def test_ol8_requires_the_go_toolchain_and_its_corresponding_sources(self):
        for rpm in self.source.glob('*.rpm'):
            rpm.rename(rpm.with_name(rpm.name.replace('.el9.', '.el8.')))
        self.checksum_files()
        with self.assertRaisesRegex(ValueError, 'Missing OL8 Go toolchain'):
            prepare(self.source, self.destination, 'a' * 40, 'icinga-stack-oraclelinux8')
        for name in ('icinga-go-toolset-1.27.5-1.nrpecustom.el8.x86_64.rpm',
                     'icinga-go-toolset-1.27.5-1.nrpecustom.el8.src.rpm',
                     'source-manifest.txt', 'licenses/LICENSE', 'licenses/PATENTS'):
            self.write(f'toolchain/{name}')
        self.checksum_files()
        with contextlib.redirect_stdout(io.StringIO()):
            prepare(self.source, self.destination, 'a' * 40, 'icinga-stack-oraclelinux8')
        with ZipFile(self.destination / 'icinga-stack-ol8-x86_64.zip') as archive:
            self.assertIn('icinga-stack-oraclelinux8/toolchain/icinga-go-toolset-1.27.5-1.nrpecustom.el8.src.rpm',
                          archive.namelist())

    def test_arch_web_archives_matching_makepkg_sources(self):
        self.source = self.source.parent / 'arch'
        for package in ('icinga-php-library', 'icingadb-web'):
            self.write(f'{package}-1.2.3-1-any.pkg.tar.zst')
            self.write(f'{package}-1.2.3-1.src.tar.gz')
            self.write(f'licenses/{package}/LICENSE')
        self.write('source-manifest.txt')
        self.checksum_files()
        manifest = self.source / 'SHA256SUMS'
        manifest.write_text(manifest.read_text().replace('  ', '  ./'), encoding='ascii')
        with contextlib.redirect_stdout(io.StringIO()):
            prepare(self.source, self.destination, 'a' * 40, 'icinga-web-arch')
        with ZipFile(self.destination / 'icinga-web-arch-x86_64.zip') as archive:
            self.assertIn('icinga-web-arch/icingadb-web-1.2.3-1.src.tar.gz', archive.namelist())

    def test_rejects_a_modified_license(self):
        (self.source / 'licenses/icingadb/LICENSE').write_text('altered', encoding='ascii')
        with self.assertRaisesRegex(ValueError, 'SHA-256 mismatch'):
            prepare(self.source, self.destination, 'a' * 40)
        self.assertFalse(self.destination.exists())
