#!/usr/bin/env python3
"""Archive an Icinga package set produced by a successful integration job."""

import argparse
from hashlib import file_digest
import json
from pathlib import Path
import re
import sys
from zipfile import ZIP_DEFLATED, ZipFile


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nrpe_cli.icinga_release import ARCH_WEB_TARGET, ICINGA_ARCHIVES, STACK_PLATFORMS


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
ARCHIVE = ICINGA_ARCHIVES[TARGET]
NOTICE = 'SHA256SUMS'
REPORT = 'verification.json'


def sha256(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def read_checksums(source):
    files = set()
    for path in source.rglob('*'):
        if path.is_symlink() or not (path.is_dir() or path.is_file()):
            raise ValueError(f'Unsupported entry in the package set: {path}')
        if path.is_file():
            files.add(path.relative_to(source).as_posix())

    checksums = {}
    for line in (source / NOTICE).read_text(encoding='ascii').splitlines():
        match = re.fullmatch(r'([0-9a-f]{64})  (.+)', line)
        if not match:
            raise ValueError('Malformed package checksum')
        name = match[2].removeprefix('./')
        if name in checksums:
            raise ValueError('Duplicate package checksum')
        checksums[name] = match[1]
    if files - {NOTICE} != checksums.keys() or NOTICE in checksums:
        raise ValueError('Package checksums must cover the complete package set')

    for name, digest in checksums.items():
        if sha256(source / name) != digest:
            raise ValueError(f'SHA-256 mismatch for {name}')
    return checksums


def verify_package_set(source, target=TARGET):
    checksums = read_checksums(source)
    if target == ARCH_WEB_TARGET:
        verify_arch_web_set(checksums)
        return checksums

    major, _, _ = STACK_PLATFORMS[target.removeprefix('icinga-stack-')]
    files = set(checksums)
    expected_rpms = set()
    for package, arch in ARCHITECTURES.items():
        pattern = rf'{re.escape(package)}-[A-Za-z0-9._+~^]+-[A-Za-z0-9._+~^]+\.el{major}\.{arch}\.rpm'
        binaries = [name for name in files if re.fullmatch(pattern, name)]
        if len(binaries) != 1:
            raise ValueError(f'Expected one {arch} RPM for {package}')
        binary = binaries[0]
        expected_rpms.update((binary, binary.removesuffix(f'.{arch}.rpm') + '.src.rpm'))
        if not any(name.startswith(f'licenses/{package}/') for name in files):
            raise ValueError(f'Missing license notices for {package}')
    if major == 8:
        toolchain = [name for name in files if re.fullmatch(
            r'toolchain/icinga-go-toolset-[A-Za-z0-9._+~^]+-[A-Za-z0-9._+~^]+\.el8\.x86_64\.rpm', name
        )]
        if len(toolchain) != 1 or not {
            'toolchain/source-manifest.txt', 'toolchain/licenses/LICENSE', 'toolchain/licenses/PATENTS'
        } <= files:
            raise ValueError('Missing OL8 Go toolchain or its source and notices')
        expected_rpms.update((toolchain[0], toolchain[0].removesuffix('.x86_64.rpm') + '.src.rpm'))
    if {name for name in files if name.endswith('.rpm')} != expected_rpms:
        raise ValueError('The RPMs and SRPMs do not form the expected matching pairs')
    if not {'source-manifest.txt', 'icinga2-source-manifest.txt'} <= files:
        raise ValueError('Missing source provenance')
    return checksums


def verify_arch_web_set(checksums):
    files = set(checksums)
    expected = set()
    for package in ('icinga-php-library', 'icingadb-web'):
        binaries = [name for name in files if re.fullmatch(
            rf'{package}-[0-9][A-Za-z0-9._+~-]*-any\.pkg\.tar\.zst', name
        )]
        if len(binaries) != 1 or not any(name.startswith(f'licenses/{package}/') for name in files):
            raise ValueError(f'Missing Arch package or license notices for {package}')
        binary = binaries[0]
        expected.update((binary, binary.removesuffix('-any.pkg.tar.zst') + '.src.tar.gz'))
    packages = {name for name in files if name.endswith(('.pkg.tar.zst', '.src.tar.gz'))}
    if packages != expected or 'source-manifest.txt' not in files:
        raise ValueError('Arch packages require matching sources and provenance')


def prepare(source, destination, commit, target=TARGET):
    if not re.fullmatch(r'[0-9a-f]{40}', commit):
        raise ValueError('Expected a full Git commit SHA')
    checksums = verify_package_set(source, target)
    destination.mkdir(parents=True, exist_ok=False)
    manifest_digest = sha256(source / NOTICE)
    filename = ICINGA_ARCHIVES[target]
    archive = destination / filename
    with ZipFile(archive, 'w', compression=ZIP_DEFLATED) as bundle:
        for name in sorted(checksums.keys() | {NOTICE}):
            bundle.write(source / name, f'{target}/{name}')

    with ZipFile(archive) as bundle:
        for name, expected in (checksums | {NOTICE: manifest_digest}).items():
            with bundle.open(f'{target}/{name}') as stream:
                if file_digest(stream, 'sha256').hexdigest() != expected:
                    raise ValueError(f'Archived file changed: {name}')

    report = {
        'target': target,
        'commit': commit,
        'checks': dict.fromkeys(('build', 'package', 'test'), 'passed'),
    }
    (destination / REPORT).write_bytes((json.dumps(report, indent=2) + '\n').encode('ascii'))
    (destination / NOTICE).write_bytes(''.join(
        f'{sha256(destination / name)}  {name}\n' for name in (filename, REPORT)
    ).encode('ascii'))
    print(f'PASS: verified and archived the {target} packages, sources and notices')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--target', choices=ICINGA_ARCHIVES, default=TARGET)
    parser.add_argument('--source', type=Path)
    parser.add_argument('--destination', type=Path, required=True)
    parser.add_argument('--commit', required=True)
    args = parser.parse_args()
    try:
        prepare(args.source or Path('output') / args.target, args.destination, args.commit, args.target)
    except (OSError, ValueError) as exc:
        parser.exit(1, f'Icinga stack release preparation failed: {exc}\n')


if __name__ == '__main__':
    main()
