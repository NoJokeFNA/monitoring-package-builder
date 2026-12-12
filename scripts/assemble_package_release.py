#!/usr/bin/env python3
"""Combine verified NRPE and Icinga artifacts from the same commit."""

import argparse
from hashlib import file_digest
import json
from pathlib import Path
import re
import shutil
import sys
import tarfile
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nrpe_cli.release import digest, public_archive_metadata
from nrpe_cli.signing import ICINGA_CORE_ARCHIVE, ICINGA_STACK_ARCHIVE, check_assets, payloads


MANIFEST = 'SHA256SUMS'
NOTES = 'RELEASE_NOTES.md'
REPORT = 'verification.json'


def verify_input(path, names, notes=False):
    expected = names | {MANIFEST} | ({NOTES} if notes else set())
    entries = list(path.iterdir())
    if {entry.name for entry in entries} != expected or any(
        entry.is_symlink() or not entry.is_file() for entry in entries
    ):
        raise ValueError(f'Unexpected artifact files in {path}')
    lines = (path / MANIFEST).read_text(encoding='ascii').splitlines()
    if len(lines) != len(names) or set(lines) != {f'{digest(path / name)}  {name}' for name in names}:
        raise ValueError(f'Incorrect artifact checksums in {path}')


def verification(path, target, commit):
    report = json.loads((path / REPORT).read_text(encoding='utf-8'))
    if (report.get('target') != target or report.get('commit') != commit
            or report.get('checks') != dict.fromkeys(('build', 'package', 'test'), 'passed')):
        raise ValueError(f'Unexpected verification report for {target}')
    return report


def stack_versions(stack, core, binary, source):
    prefix = 'icinga-stack-oraclelinux9/'
    with ZipFile(stack / ICINGA_STACK_ARCHIVE) as archive:
        for name in (binary, source):
            with archive.open(prefix + name) as member:
                if file_digest(member, 'sha256').hexdigest() != digest(core / name):
                    raise ValueError(f'Icinga stack differs from the verified core: {name}')
        versions = {}
        for package in ('icinga2', 'icingadb', 'icingaweb2', 'icingadb-web'):
            pattern = rf'{prefix}{package}-([0-9]+\.[0-9]+\.[0-9]+)-[0-9]+\.nrpecustom\.el9\.(?:x86_64|noarch)\.rpm'
            matches = [match[1] for name in archive.namelist() if (match := re.fullmatch(pattern, name))]
            if len(matches) != 1:
                raise ValueError(f'Expected one OL9 binary in the stack for {package}')
            versions[package] = matches[0]
    return versions


def combine(nrpe, core, stack, commit, destination):
    if not re.fullmatch(r'[0-9a-f]{40}', commit):
        raise ValueError('Expected a full Git commit SHA')
    check_assets(nrpe)
    release = json.loads((nrpe / 'release.json').read_text(encoding='utf-8'))
    if release.get('commit') != commit:
        raise ValueError('NRPE artifact belongs to another commit')

    core_report = verification(core, 'icinga2-oraclelinux9', commit)
    binary = core_report.get('artifact', {}).get('file', '')
    match = re.fullmatch(r'icinga2-(([0-9]+\.[0-9]+\.[0-9]+)-[0-9]+\.nrpecustom\.el9)\.x86_64\.rpm', binary)
    if not match or core_report['artifact'].get('version') != match[1]:
        raise ValueError('Unexpected OL9 core package name or version')
    source = binary.replace('.x86_64.rpm', '.src.rpm')
    notices = f'icinga2-{match[2]}-oraclelinux9-notices.tar.gz'
    verify_input(core, {binary, source, notices, REPORT}, notes=True)
    verification(stack, 'icinga-stack-oraclelinux9', commit)
    verify_input(stack, {ICINGA_STACK_ARCHIVE, REPORT})
    versions = stack_versions(stack, core, binary, source)

    destination.mkdir(parents=True, exist_ok=False)
    for name in payloads('regular') - {NOTES, 'release.json'}:
        shutil.copyfile(nrpe / name, destination / name)
    with tarfile.open(destination / ICINGA_CORE_ARCHIVE, 'w:gz') as archive:
        for path in sorted(core.iterdir()):
            archive.add(path, arcname=path.name, filter=public_archive_metadata)
    shutil.copyfile(stack / ICINGA_STACK_ARCHIVE, destination / ICINGA_STACK_ARCHIVE)
    release['icinga'] = {
        'target': 'oraclelinux9-x86_64',
        'core_archive': ICINGA_CORE_ARCHIVE,
        'stack_archive': ICINGA_STACK_ARCHIVE,
        'versions': versions,
    }
    (destination / 'release.json').write_text(json.dumps(release, indent=2) + '\n', encoding='utf-8')
    notes = [
        f'Workflow commit: `{commit}`.', '',
        '## NRPE', '',
        '| Distribution target | Version | Download |', '| --- | --- | --- |',
    ]
    for target in release['targets']:
        name, version = target['target'], target['artifact']['version']
        filename = f'nrpe-custom-{name}.tar.gz'
        notes.append(f'| {name} amd64 | {version} | `{filename}` |')
    notes.extend([
        '', 'NRPE arguments remain disabled by default. Bash command substitution stays disabled.',
        '', '## Icinga for Oracle Linux 9 x86_64', '',
        f'- Core and agent package {versions["icinga2"]} in `{ICINGA_CORE_ARCHIVE}`.',
        f'- Full stack in `{ICINGA_STACK_ARCHIVE}` with Icinga 2 {versions["icinga2"]}, '
        f'Icinga DB {versions["icingadb"]}, Icinga Web {versions["icingaweb2"]}, '
        f'and Icinga DB Web {versions["icingadb-web"]}.',
        '', 'The downloads include corresponding sources and license notices. Verify the files with '
        '`SHA256SUMS`. The RPMs are unsigned. See the installation guides in `workflow-source.tar.gz`.', '',
    ])
    (destination / NOTES).write_text('\n'.join(notes), encoding='utf-8')
    (destination / MANIFEST).write_text(''.join(
        f'{digest(destination / name)}  {name}\n' for name in sorted(payloads('unified'))
    ), encoding='ascii', newline='\n')
    check_assets(destination, profile='unified')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ('nrpe', 'core', 'stack', 'destination'):
        parser.add_argument('--' + option, type=Path, required=True)
    parser.add_argument('--commit', required=True)
    args = parser.parse_args()
    combine(args.nrpe, args.core, args.stack, args.commit, args.destination)


if __name__ == '__main__':
    main()
