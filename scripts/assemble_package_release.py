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
from nrpe_cli.icinga_release import ARCH_WEB_TARGET, ICINGA_ARCHIVES, STACK_PLATFORMS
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


def rpm_versions(archive, target):
    major, _, _ = STACK_PLATFORMS[target.removeprefix('icinga-stack-')]
    versions = {}
    for package in ('icinga2', 'icingadb', 'icingaweb2', 'icingadb-web'):
        pattern = rf'{target}/{package}-([0-9]+\.[0-9]+\.[0-9]+)-[0-9]+\.nrpecustom\.el{major}\.(?:x86_64|noarch)\.rpm'
        matches = [match[1] for name in archive.namelist() if (match := re.fullmatch(pattern, name))]
        if len(matches) != 1:
            raise ValueError(f'Expected one {target} binary for {package}')
        versions[package] = matches[0]
    return versions


def stack_versions(stack, core, binary, source):
    prefix = 'icinga-stack-oraclelinux9/'
    with ZipFile(stack / ICINGA_STACK_ARCHIVE) as archive:
        for name in (binary, source):
            with archive.open(prefix + name) as member:
                if file_digest(member, 'sha256').hexdigest() != digest(core / name):
                    raise ValueError(f'Icinga stack differs from the verified core: {name}')
        return rpm_versions(archive, 'icinga-stack-oraclelinux9')


def arch_web_versions(archive):
    versions = {}
    for package in ('icinga-php-library', 'icingadb-web'):
        pattern = rf'{ARCH_WEB_TARGET}/{package}-([0-9][A-Za-z0-9._+~]*)-[0-9.]+-any\.pkg\.tar\.zst'
        matches = [match[1] for name in archive.namelist() if (match := re.fullmatch(pattern, name))]
        if len(matches) != 1:
            raise ValueError(f'Expected one Arch binary for {package}')
        versions[package] = matches[0]
    return versions


def platform_releases(platforms, commit):
    expected = {target: name for target, name in ICINGA_ARCHIVES.items() if name != ICINGA_STACK_ARCHIVE}
    if {path.name for path in platforms.iterdir()} != {'platform-' + target for target in expected}:
        raise ValueError('Expected every Icinga platform artifact')
    releases = {}
    for target, filename in expected.items():
        path = platforms / ('platform-' + target)
        verify_input(path, {filename, REPORT})
        report = verification(path, target, commit)
        with ZipFile(path / filename) as archive:
            report['versions'] = (arch_web_versions(archive) if target == ARCH_WEB_TARGET
                                  else rpm_versions(archive, target))
        report['archive'] = filename
        releases[target] = report
    return releases


def combine(nrpe, core, stack, commit, destination, platforms):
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
    releases = platform_releases(platforms, commit)

    destination.mkdir(parents=True, exist_ok=False)
    for name in payloads('regular') - {NOTES, 'release.json'}:
        shutil.copyfile(nrpe / name, destination / name)
    with tarfile.open(destination / ICINGA_CORE_ARCHIVE, 'w:gz') as archive:
        for path in sorted(core.iterdir()):
            archive.add(path, arcname=path.name, filter=public_archive_metadata)
    shutil.copyfile(stack / ICINGA_STACK_ARCHIVE, destination / ICINGA_STACK_ARCHIVE)
    for target, report in releases.items():
        filename = report['archive']
        shutil.copyfile(platforms / ('platform-' + target) / filename, destination / filename)
    release['icinga'] = {
        'target': 'oraclelinux9-x86_64',
        'core_archive': ICINGA_CORE_ARCHIVE,
        'stack_archive': ICINGA_STACK_ARCHIVE,
        'versions': versions,
        'platforms': releases,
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
    ])
    notes.extend(['', '## Additional Icinga platforms', '', '| Platform | Download |', '| --- | --- |'])
    for target, report in releases.items():
        label = 'Arch Linux (DB Web and PHP Library)' if target == ARCH_WEB_TARGET else (
            STACK_PLATFORMS[target.removeprefix('icinga-stack-')][2] + ' x86_64'
        )
        notes.append(f'| {label} | `{report["archive"]}` |')
    notes.extend([
        '', 'The downloads include corresponding sources and license notices. Verify the files with '
        '`SHA256SUMS`. The RPMs are unsigned. See the installation guides in `workflow-source.tar.gz`.', '',
    ])
    (destination / NOTES).write_text('\n'.join(notes), encoding='utf-8')
    (destination / MANIFEST).write_text(''.join(
        f'{digest(destination / name)}  {name}\n' for name in sorted(payloads('multi-platform'))
    ), encoding='ascii', newline='\n')
    check_assets(destination, profile='multi-platform')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ('nrpe', 'core', 'stack', 'platforms', 'destination'):
        parser.add_argument('--' + option, type=Path, required=True)
    parser.add_argument('--commit', required=True)
    args = parser.parse_args()
    combine(args.nrpe, args.core, args.stack, args.commit, args.destination, args.platforms)


if __name__ == '__main__':
    main()
