import json
from pathlib import Path
import tarfile
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from scripts.assemble_package_release import combine
from nrpe_cli.release import digest
from nrpe_cli.signing import ICINGA_CORE_ARCHIVE, ICINGA_STACK_ARCHIVE, check_assets, payloads


class UnifiedReleaseTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        self.nrpe, self.core, self.stack, self.output = [
            root / name for name in ('nrpe', 'core', 'stack', 'release')
        ]
        self.commit = 'a' * 40
        self.binary = 'icinga2-2.16.7-1.nrpecustom.el9.x86_64.rpm'
        self.srpm = self.binary.replace('.x86_64.rpm', '.src.rpm')
        self.core_names = {self.binary, self.srpm, 'icinga2-2.16.7-oraclelinux9-notices.tar.gz', 'verification.json'}
        for path in (self.nrpe, self.core, self.stack):
            path.mkdir()
        for name in payloads('regular'):
            (self.nrpe / name).write_bytes(name.encode())
        (self.nrpe / 'release.json').write_text(json.dumps({
            'commit': self.commit, 'targets': [{'target': 'debian13', 'artifact': {'version': '4.1.1'}}],
        }))
        self.checksum(self.nrpe, payloads('regular'))
        for name in self.core_names | {'RELEASE_NOTES.md'}:
            (self.core / name).write_bytes(name.encode())
        self.report(self.core, 'icinga2-oraclelinux9',
                    artifact={'file': self.binary, 'version': '2.16.7-1.nrpecustom.el9'})
        self.checksum(self.core, self.core_names)
        self.report(self.stack, 'icinga-stack-oraclelinux9')
        self.write_stack()

    def report(self, path, target, **extra):
        (path / 'verification.json').write_text(json.dumps({
            'target': target, 'commit': self.commit,
            'checks': dict.fromkeys(('build', 'package', 'test'), 'passed'), **extra,
        }))

    def checksum(self, path, names):
        (path / 'SHA256SUMS').write_text(''.join(f'{digest(path / name)}  {name}\n' for name in sorted(names)))

    def write_stack(self, srpm=None):
        with ZipFile(self.stack / ICINGA_STACK_ARCHIVE, 'w') as archive:
            prefix = 'icinga-stack-oraclelinux9/'
            archive.write(self.core / self.binary, prefix + self.binary)
            archive.writestr(prefix + self.srpm, srpm or (self.core / self.srpm).read_bytes())
            for name in ('icingadb-1.6.0-1.nrpecustom.el9.x86_64.rpm',
                         'icingaweb2-2.14.1-1.nrpecustom.el9.noarch.rpm',
                         'icingadb-web-1.5.2-1.nrpecustom.el9.noarch.rpm'):
                archive.writestr(prefix + name, name)
        self.checksum(self.stack, {ICINGA_STACK_ARCHIVE, 'verification.json'})

    def combine(self):
        combine(self.nrpe, self.core, self.stack, self.commit, self.output)

    def test_release_contains_separate_verified_downloads(self):
        self.combine()
        check_assets(self.output, profile='unified')
        with tarfile.open(self.output / ICINGA_CORE_ARCHIVE) as archive:
            self.assertEqual(set(archive.getnames()), self.core_names | {'RELEASE_NOTES.md', 'SHA256SUMS'})
        metadata = json.loads((self.output / 'release.json').read_text())
        self.assertEqual(metadata['icinga']['versions']['icingadb-web'], '1.5.2')
        self.assertIn('nrpe-custom-debian13.tar.gz', (self.output / 'RELEASE_NOTES.md').read_text())

    def test_missing_stack_file_aborts_assembly(self):
        (self.stack / ICINGA_STACK_ARCHIVE).unlink()
        with self.assertRaisesRegex(ValueError, 'Unexpected artifact files'):
            self.combine()
        self.assertFalse(self.output.exists())

    def test_corrupt_stack_file_aborts_assembly(self):
        (self.stack / ICINGA_STACK_ARCHIVE).write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'Incorrect artifact checksums'):
            self.combine()

    def test_mixed_core_and_stack_aborts_even_with_fresh_checksums(self):
        self.write_stack(srpm=b'a different build of the same upstream version')
        with self.assertRaisesRegex(ValueError, 'differs from the verified core'):
            self.combine()

    def test_another_commit_is_rejected(self):
        (self.nrpe / 'release.json').write_text(json.dumps({'commit': 'b' * 40}))
        self.checksum(self.nrpe, payloads('regular'))
        with self.assertRaisesRegex(ValueError, 'another commit'):
            self.combine()
