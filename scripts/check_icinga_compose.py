"""Check that Compose resolves the platform inputs used by the Icinga release."""

import json
import os
from pathlib import Path
import subprocess
import sys

from nrpe_cli.icinga_release import ARCH_WEB_TARGET, ORACLE9_STACK_TARGET, build_matrix


ROOT = Path(__file__).resolve().parents[1]


def services(filename, **variables):
    result = subprocess.run(
        ['docker', 'compose', '-f', filename, '--profile', '*', 'config', '--format', 'json'],
        cwd=ROOT, env={**os.environ, 'NRPE_CA_PEM': '', **variables},
        stdout=subprocess.PIPE, check=True,
    )
    return json.loads(result.stdout)['services']


def require(actual, expected, description):
    if actual != expected:
        raise ValueError(f'{description}: expected {expected!r}, got {actual!r}')


def check():
    oracle = services('compose.icinga-stack.yaml')
    rows = [*build_matrix()['include'], {'target': ORACLE9_STACK_TARGET}]
    for row in rows:
        target = row['target']
        if target == ARCH_WEB_TARGET:
            arch = services('compose.icinga-arch.yaml')
            require(arch[target]['platform'], 'linux/amd64', target)
            print(f'Compose configuration matches {target}')
            continue

        platform = target.removeprefix('icinga-stack-')
        core = f'icinga2-{platform}'
        if 'distro' in row:
            resolved = services('compose.icinga-stack-el.yaml', EL_DISTRO=row['distro'],
                                EL_IMAGE=row['image'], EL_MAJOR=row['major'])
            names = ('icinga2', 'icinga-stack', 'test-icinga-stack')
            build_args = {'EL_IMAGE': row['image'], 'ORACLE_MAJOR': row['major']}
        else:
            resolved = oracle
            names = (core, target, f'test-{target}')
            build_args = {'ORACLE_MAJOR': platform.removeprefix('oraclelinux')}
            if target == ORACLE9_STACK_TARGET:
                # The OL9 stack consumes a core artifact and uses the Dockerfile defaults.
                names = names[1:]
                build_args = {}

        for name in names:
            service = resolved[name]
            require(service['platform'], 'linux/amd64', f'{target} {name} platform')
            args = service['build'].get('args', {})
            for key, value in build_args.items():
                require(args.get(key), value, f'{target} {name} build argument {key}')

        for name, mount, directory in ((names[-2], '/core', core), (names[-1], '/packages', target)):
            volume = next((item for item in resolved[name]['volumes'] if item['target'] == mount), {})
            require(Path(volume.get('source', '')), ROOT / 'output' / directory, f'{target} {mount} source')
            require(volume.get('read_only'), True, f'{target} {mount} read-only mount')
        print(f'Compose configuration matches {target}')


if __name__ == '__main__':
    try:
        check()
    except (KeyError, OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f'Icinga Compose configuration check failed: {error}')
