"""User-facing commands for Monitoring Package Builder."""

import argparse
import os
from pathlib import Path
import subprocess
import sys

from .certificates import prepared_certificate
from .controller import execute
from .cleanup import clean
from .docker import check_docker
from .diagnostics import FailureDiagnostics
from .state import ROOT, artifact, reports
from .targets import TARGETS, DEFAULT_TARGETS, ARCH_NOTICE, package_files


def doctor(root):
    print("Checking project files...")
    required = ("compose.yaml", "compose.test.yaml",
                "docker/debian/build.Dockerfile", "docker/debian/test.Dockerfile",
                "docker/sles12sp3/build.Dockerfile", "docker/sles12sp3/test.Dockerfile",
                "scripts/build.sh", "scripts/export_debian_sources.py", "scripts/verify.sh",
                "scripts/integration-test.sh", "scripts/test-nrpe-protocol.sh",
                "docker/archlinux/build.Dockerfile", "docker/archlinux/test.Dockerfile",
                "scripts/build-arch.sh", "scripts/integration-test-arch.sh", "scripts/arch_source.py",
                "packaging/archlinux/PKGBUILD", "packaging/archlinux-source.json",
                "docker/icinga2-oraclelinux9/build.Dockerfile", "docker/icinga2-oraclelinux9/test.Dockerfile",
                "scripts/build-icinga2-oraclelinux9.sh", "scripts/integration-test-icinga2-oraclelinux9.sh",
                "packaging/icinga2-oraclelinux9/icinga2.spec", "packaging/icinga2-oraclelinux9/NOTICE.md",
                "packaging/icinga2-oraclelinux9/LGPL-2.1.txt",
                "scripts/build-sles.sh", "scripts/build-sles-user.sh", "scripts/integration-test-sles.sh",
                "scripts/prepare_sles_inputs.py", "scripts/sles_source.py", "scripts/fetch_sles_packages.py",
                "scripts/verify-sles-packages.sh", "scripts/verify-sles-environment.sh",
                "scripts/setup-debian-repositories.sh", "scripts/install-ca-certificate.sh",
                "packaging/sles12sp3-source.json",
                "packaging/sles12sp3-user-source.json", "packaging/sles12sp3-macros-source.json",
                "packaging/sles12sp3-bootstrap.json", "packaging/sles12sp3-suse.asc")
    missing = [name for name in required if not (root / name).is_file()]
    if missing:
        raise RuntimeError("Missing project files: " + ", ".join(missing))
    print("Checking Docker Engine, Linux containers, and Compose v2...")
    docker = check_docker()
    for filename in ("compose.yaml", "compose.test.yaml"):
        print(f"Checking {filename}...")
        result = subprocess.run(
            [docker, "compose", "-f", filename, "--profile", "integration", "config", "--quiet"],
            cwd=root, capture_output=True, text=True, timeout=30, check=False,
        )
        if result.returncode:
            raise RuntimeError(f"Invalid {filename}: {result.stderr.strip()}")
    print("PASS: Local prerequisites and Compose configuration are ready.")
    print("This does not check package repository access from build containers.")
    return 0


def show_status(root):
    history = reports(root)
    width = max(map(len, TARGETS)) + 2
    print(f"{'Target':<{width}}Version                      Integration / artifact status")
    for target in TARGETS:
        lock = root / ".nrpe" / "locks" / target
        if lock.exists():
            print(f"{target:<{width}}LOCKED: active or interrupted run; inspect {lock}")
            continue
        try:
            current = artifact(root, target)
        except (OSError, RuntimeError) as exc:
            print(f"{target:<{width}}{exc}")
            continue
        outcome = "not tested"
        for report in history:
            result = report.get("targets", {}).get(target, {})
            tested = result.get("artifact")
            if result.get("test", "not run") == "not run":
                continue
            if tested == current:
                outcome = f"{result['test']} (run {report['id']})"
                break
        print(f"{target:<{width}}{current['version']:<29}{outcome}")
        print(f"  SHA-256: {current['sha256']}")
    if history:
        last = history[0]
        print(f"Latest run: {last['id']} ({last['action']}, {last['status']})")
    else:
        print("No recorded runs. Status is based on local artifacts only.")
    print("Test results identify package bytes, not the current source checkout.")
    return 0


def show_logs(root, run_id=None):
    history = reports(root)
    matches = [item for item in history if run_id is None or item["id"] == run_id]
    if not matches:
        raise RuntimeError("No matching run. Use status to find a recorded run ID.")
    report = matches[0]
    print(f"Run {report['id']}: {report['action']} ({report['status']})")
    path = root / ".nrpe" / "runs" / report["id"] / "run.log"
    if path.is_file():
        with path.open(encoding="utf-8", errors="replace") as log:
            for line in log:
                print(line, end="")
    else:
        print("No container output was recorded.")
    if report.get("error"):
        print(f"ERROR: {report['error']}")
    if report.get('hint'):
        print('HINT: ' + report['hint'])
    return 0


def parser():
    result = argparse.ArgumentParser(description="Build, test, and inspect Linux packages for monitoring software.")
    commands = result.add_subparsers(dest="action")
    for action, help_text in (
        ("build", "Build packages and check their exported artifacts"),
        ("test", "Install and test existing packages without rebuilding"),
        ("verify", "Build packages and run their integration tests"),
    ):
        command = commands.add_parser(action, help=help_text)
        command.add_argument("targets", nargs="+", choices=(*TARGETS, "all"), metavar="TARGET",
                             help="one or more targets: " + ", ".join(TARGETS) + "; or all (regular targets only)")
        command.add_argument("--pull", action="store_true",
                             help="check for updated base images before building images")
        trust = command.add_mutually_exclusive_group()
        trust.add_argument("--ca-cert", metavar="FILE",
                             help="optional company CA in PEM or DER format (.cer/.crt/.pem); or set NRPE_CA_CERT")
        trust.add_argument("--no-ca-cert", action="store_true",
                           help="do not use a company CA, even if NRPE_CA_CERT is set")
        if action != "test":
            command.add_argument("--rebuild", action="store_true",
                                 help="explicitly allow rebuilding existing package outputs")
    commands.add_parser("doctor", help="Diagnose Docker and project configuration")
    commands.add_parser("status", help="Show local packages and recorded test results (no Docker required)")
    cleanup = commands.add_parser('clean', help='Preview expired local runs; delete only with --apply')
    cleanup.add_argument('--older-than', type=int, default=30, metavar='DAYS',
                         help='minimum age of completion and files in days (default: 30)')
    cleanup.add_argument('--keep-runs', type=int, default=5, metavar='COUNT',
                         help='retain at least this many newest runs, plus current evidence (default: 5)')
    cleanup.add_argument('--image', action='append', default=[], metavar='REFERENCE',
                         help='Explicit project image tag to remove; may be repeated')
    cleanup.add_argument('--apply', action='store_true', help='Perform the displayed cleanup instead of previewing')
    diagnose = commands.add_parser('diagnose', help='Explain recognized failures in a local log without executing it')
    diagnose.add_argument('file', type=Path, metavar='FILE')
    diagnose.add_argument('--context', choices=('build', 'nrpe'), default='build',
                          help='build/download errors (default) or a deployed NRPE/client log')
    diagnose.add_argument('--ca-configured', action='store_true', help='A build CA was supplied for the recorded run')
    logs = commands.add_parser("logs", help="Display output from a recorded run (no Docker required)")
    selection = logs.add_mutually_exclusive_group()
    selection.add_argument("--last", action="store_true", help="Show the latest run (default)")
    selection.add_argument("--run", metavar="ID", help="Show a specific run")
    return result


def main(argv=None, root=ROOT):
    if sys.version_info < (3, 11):
        print("ERROR: Monitoring Package Builder requires Python 3.11 or newer on the workstation.", file=sys.stderr)
        return 2
    argv = sys.argv[1:] if argv is None else argv
    if not argv and sys.stdin.isatty() and sys.stdout.isatty():
        try:
            from .menu import run_menu
            return run_menu(root, lambda arguments: main(arguments, root))
        except (OSError, RuntimeError) as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1
        except EOFError:
            return 0
        except KeyboardInterrupt:
            print("\nCancelled.", file=sys.stderr)
            return 130
    command_parser = parser()
    args = command_parser.parse_args(argv)
    if args.action is None:
        command_parser.print_help()
        return 0
    try:
        if args.action == "doctor":
            return doctor(root)
        if args.action == "status":
            return show_status(root)
        if args.action == "logs":
            return show_logs(root, args.run)
        if args.action == 'clean':
            return clean(root, args.older_than, args.keep_runs, args.image, args.apply)
        if args.action == 'diagnose':
            diagnostics = FailureDiagnostics()
            with args.file.open(encoding='utf-8', errors='replace') as log:
                for line in iter(lambda: log.readline(65536), ''):
                    diagnostics.observe(line)
            print(diagnostics.hint(args.ca_configured, args.context)
                  or 'No recognized failure found. This does not establish a successful run.')
            return 0
        if "all" in args.targets and len(args.targets) != 1:
            command_parser.error("Use 'all' alone, or list specific targets.")
        targets = list(DEFAULT_TARGETS) if args.targets == ["all"] else list(dict.fromkeys(args.targets))
        if "archlinux" in targets:
            print("NOTICE: " + ARCH_NOTICE)
        rebuild = getattr(args, "rebuild", False)
        if args.action in ("build", "verify") and not rebuild:
            existing = [target for target in targets if package_files(root, target)]
            if existing:
                print("Existing package output: " + ", ".join(existing))
                if not sys.stdin.isatty() or not sys.stdout.isatty():
                    raise RuntimeError("Use --rebuild to replace existing packages, or use test to test them.")
                try:
                    answer = input("Rebuild the selected targets? [y/N]: ").strip().lower()
                except EOFError:
                    answer = ""
                if answer not in ("y", "yes"):
                    print("Cancelled; existing packages were kept.")
                    return 0
                rebuild = True
        options = {"rebuild": rebuild, "pull": args.pull}
        with prepared_certificate(None if args.no_ca_cert else args.ca_cert or os.environ.get("NRPE_CA_CERT")) as certificate:
            if certificate is not None:
                options["ca_cert"] = certificate
            return execute(args.action, targets, root, **options)
    except (OSError, RuntimeError, subprocess.TimeoutExpired, subprocess.CalledProcessError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nCancelled.", file=sys.stderr)
        return 130
