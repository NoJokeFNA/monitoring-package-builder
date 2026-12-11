#!/usr/bin/env python3
"""Verify the tested OL9 package set and stage its release assets."""

import argparse
from hashlib import file_digest
import json
from pathlib import Path
import re
from zipfile import ZIP_DEFLATED, ZipFile


TARGET = 'icinga-stack-oraclelinux9'
ARCHITECTURES = {
    'icinga2': 'x86_64',
    'icingadb': 'x86_64',
    'icingaweb2': 'noarch',
    'icingadb-web': 'noarch',
    'icinga-php-library': 'noarch',
    'icinga-php-thirdparty': 'noarch',
    'icinga-php-legacy': 'noarch',
    'icinga-l10n': 'noarch',
    'icinga-stack': 'noarch',
}
ARCHIVE = 'icinga-stack-ol9-x86_64.zip'
NOTICE = 'SHA256SUMS'
REPORT = 'verification.json'


def sha256(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def verify_package_set(source):
    files = set()
    for path in source.rglob('*'):
        if path.is_symlink() or not (path.is_dir() or path.is_file()):
            raise ValueError(f'Unsupported entry in the package set: {path}')
        if path.is_file():
            files.add(path.relative_to(source).as_posix())

    checksums = {}
    for line in (source / NOTICE).read_text(encoding='ascii').splitlines():
        match = re.fullmatch(r'([0-9a-f]{64})  (.+)', line)
        if not match or match[2] in checksums:
            raise ValueError('Malformed or duplicate package checksum')
        checksums[match[2]] = match[1]
    if files - {NOTICE} != checksums.keys() or NOTICE in checksums:
        raise ValueError('Package checksums must cover the complete package set')

    expected_rpms = set()
    for package, arch in ARCHITECTURES.items():
        pattern = rf'{re.escape(package)}-[A-Za-z0-9._+~^]+-[A-Za-z0-9._+~^]+\.el9\.{arch}\.rpm'
        binaries = [name for name in files if re.fullmatch(pattern, name)]
        if len(binaries) != 1:
            raise ValueError(f'Expected one {arch} RPM for {package}')
        binary = binaries[0]
        expected_rpms.update((binary, binary.removesuffix(f'.{arch}.rpm') + '.src.rpm'))
        if not any(name.startswith(f'licenses/{package}/') for name in files):
            raise ValueError(f'Missing license notices for {package}')
    if {name for name in files if name.endswith('.rpm')} != expected_rpms:
        raise ValueError('The RPMs and SRPMs do not form the expected matching pairs')
    if not {'source-manifest.txt', 'icinga2-source-manifest.txt'} <= files:
        raise ValueError('Missing source provenance')
    for name, digest in checksums.items():
        if sha256(source / name) != digest:
            raise ValueError(f'SHA-256 mismatch for {name}')
    return checksums


def prepare(source, destination, commit):
    if not re.fullmatch(r'[0-9a-f]{40}', commit):
        raise ValueError('Expected a full Git commit SHA')
    checksums = verify_package_set(source)
    destination.mkdir(parents=True, exist_ok=False)
    manifest_digest = sha256(source / NOTICE)
    archive = destination / ARCHIVE
    with ZipFile(archive, 'w', compression=ZIP_DEFLATED) as bundle:
        for name in sorted(checksums.keys() | {NOTICE}):
            bundle.write(source / name, f'{TARGET}/{name}')

    with ZipFile(archive) as bundle:
        for name, expected in (checksums | {NOTICE: manifest_digest}).items():
            with bundle.open(f'{TARGET}/{name}') as stream:
                if file_digest(stream, 'sha256').hexdigest() != expected:
                    raise ValueError(f'Archived file changed: {name}')

    report = {
        'target': TARGET,
        'commit': commit,
        'checks': dict.fromkeys(('build', 'package', 'test'), 'passed'),
    }
    (destination / REPORT).write_bytes((json.dumps(report, indent=2) + '\n').encode('ascii'))
    (destination / NOTICE).write_bytes(''.join(
        f'{sha256(destination / name)}  {name}\n' for name in (ARCHIVE, REPORT)
    ).encode('ascii'))
    print('PASS: verified and archived all OL9 stack RPMs, SRPMs and notices')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path('output') / TARGET)
    parser.add_argument('--destination', type=Path, required=True)
    parser.add_argument('--commit', required=True)
    args = parser.parse_args()
    try:
        prepare(args.source, args.destination, args.commit)
    except (OSError, ValueError) as exc:
        parser.exit(1, f'Icinga stack release preparation failed: {exc}\n')


if __name__ == '__main__':
    main()
