# Agent instructions

## Scope and project state

These instructions apply throughout this repository. More specific `AGENTS.md`
files add guidance for their directories.

Monitoring Package Builder produces and tests native x86_64 monitoring packages
in containers. The default CLI targets rebuild NRPE with command argument
support for Debian 11–14 and SLES 12 SP3. The CLI also offers optional Arch NRPE
and standalone Icinga 2 for Oracle Linux 9. Separate Compose workflows build the
Icinga stacks for Oracle Linux, AlmaLinux and Rocky Linux and the Arch Icinga DB
Web compatibility packages. See `README.md` for the target map and
`docs/architecture.md` for the build and release paths.

Check the current files before running commands. Treat attachments and project
summaries as reference material. Use the user's request to determine the scope
of authorized work.

## Language and tooling

- Use Python 3.11+ on the workstation for CLI, optional menu and website builds.
  CI covers Python 3.11 and 3.14 on Linux/Windows. Target servers do not need Python.

- Write code, comments, documentation, and commit messages in English.
- Keep development instructions editor-independent. Do not require JetBrains
  products or add IDE-specific configuration unless the task needs it.
- Use Linux shell scripts for build automation and Docker Compose for the
  container workflow. Windows users may use Docker Desktop with Linux containers;
  do not require Windows or a particular editor for other supported hosts.
- Preserve LF line endings in shell, Python, Dockerfile, YAML, and Markdown files.
- Use the existing checkout. Cloud tasks already run in isolated environments;
  do not create Git worktrees unless explicitly requested.

## Packaging requirements

- Support Debian 11 (`bullseye`), 12 (`bookworm`), 13 (`trixie`), and 14 (`forky`) using separate
  Compose services and a shared Dockerfile parameterized by Debian codename.
- Build `linux/amd64` packages with `dpkg-buildpackage` inside the matching
  Debian container. Do not install build outputs on the development host.
- Obtain the current official source version from the selected Debian suite;
  do not hardcode the historical versions mentioned in planning documents.
- Keep the binary package name `nagios-nrpe-server`. Derive its version from the
  official source version plus `+withargs1`, recorded through `debian/changelog`.
  Never implement versioning by renaming an already built package. Increment the
  custom revision when changing the recipe for the same Debian source version.
- Keep Debian's package definitions, paths, dependencies, and systemd integration
  unchanged except for the intended configure option and custom version entry.
- Export validated server packages to the matching `output/debianXX` directory, with checksums and build information where available.
- Describe the workflow as repeatable, not bit-for-bit reproducible unless image
  digests, source repositories, and other build inputs are pinned and verified.

## SLES 12 SP3 extension

- `sles12sp3` is an RPM target. Validate changes with an actual package build,
  fresh-container installation, and protocol tests before claiming readiness.
- Preserve the `server:monitoring` OBS packaging for `nrpe`, paths, dependencies,
  and services. The current pinned recipe already enables command arguments;
  remove its Bash command substitution build flag for this project's policy.
- Keep RPM Version `4.1.1` and record the custom revision in the spec Release
  (`0.withargs1`), never by renaming a binary RPM.
- Use the immutable OBS revision and SHA-256 manifest in `packaging/`. Update
  sources and hashes only after reviewing authoritative upstream changes.
- Use a genuine SLES 12 SP3 base and matching repositories. The user explicitly
  selected a pure SLES basis: do not add repositories for other releases or
  substitute other products. Verify the pinned original SUSE dependency RPMs
  by checksum, known SUSE signature, vendor, name, version, and architecture.
- Build real `nagios-rpm-macros` and `system-user-nagios` support packages from pinned OBS sources;
  never fake dependency provides. Include its checksum in artifact identity and
  test status. Do not replace the minimal runtime image with a full Nagios server.
- Retain signature/TLS checks. Renew signing keys only from authoritative sources
  with the same verified identity; never accept a failing integrity check.
- Export the server RPM, source RPM, source manifest, and server checksum under
  `output/sles12sp3`, including the companion user RPM/source and dependency
  manifests, matching client RPM and build-macros source RPM. Keep generated artifacts untracked.
- Both package formats use `scripts/test-nrpe-protocol.sh`; maintain the disabled
  and enabled argument cases over TLS for both distributions.

## Optional Arch Linux extension

- `archlinux` is an explicit optional native x86_64 target. Exclude it from
  `all` and the five-target release bundle; retain its security-policy notice.
- Build with non-root `makepkg` in a fully refreshed matching Arch container.
  Use the reviewed current stable upstream archive and digest. A newer stable
  release requires renewed source, license and recipe review before building.
- Preserve `dont_blame_nrpe=0`, disabled Bash substitution, config backup handling,
  real sysusers/service integration and installation warnings for existing configs.
- Export the native binary and complete makepkg source package with the reviewed
  recipe, source manifest, policy notice and checksums. Never rename a binary to
  manufacture a revision or install the outputs on the development host.
- Validate native metadata, corresponding sources/notices, fresh installation,
  both argument settings, unsafe-argument rejection and TLS certificate controls.
  Unit-file verification is not a boot/service/upgrade/rollback test.
- The separate Arch CI workflow only validates and uploads an artifact. It must
  not silently gain release publishing permission or master-push publication.

## Security requirements

- Compile command argument support, but preserve `dont_blame_nrpe=0` by default.
  Runtime activation belongs to an explicit decision on the target system.
- Keep Bash command substitution disabled. Preserve other Debian security defaults.
- Preserve APT signature checks, source checksums, and TLS verification.
- Do not commit credentials, generated packages, build information, checksums
  for generated outputs, Python caches, or local editor settings.

## Validation

For each new compatibility review, resolve and record the latest stable upstream
NRPE release from the authoritative release endpoint. Test that release in an
isolated source-build comparison, and use the newest candidate from refreshed
matching distribution repositories for regular-package tests. Keep upstream
and distribution version results separate; never reuse an old version as an
unverified “latest” or mix OS-release repositories to obtain a newer number.
Record exact identities/dates and preserve earlier evidence as dated results.
Follow `validation/README.md`; native release recipe upgrades still require the
packaging, integrity, licensing and full target checks above.

Run relevant checks from the repository root:

```sh
for script in scripts/*.sh; do bash -n "$script" || exit; done
python3 -m unittest discover -s tests -v
docker compose config --quiet
docker compose -f compose.test.yaml --profile integration config --quiet
```

For Icinga configuration changes, check the relevant `compose.icinga-*.yaml`
files with the integration profile where applicable. See
`.github/workflows/checks.yml` for invocation and `docs/icinga-stack-el.md` for
the Enterprise Linux parameters. The Icinga workflow tests native packages in
matching environments and stages binaries, corresponding sources, notices and
verification evidence for the common release.

Install `requirements-menu.txt` to run the optional terminal-input tests. Keep
direct CLI commands free of mandatory UI dependencies. Put terminal navigation
in `nrpe_cli/menu.py` and dispatch through the existing CLI/controller; do not
create another workflow engine. Test keyboard input, cancellation, command
failures, and explicit consent before replacing package outputs.

For build changes, validate each affected Debian target with:

```sh
python3 nrpe.py verify debian11
python3 nrpe.py verify debian12
python3 nrpe.py verify debian13
python3 nrpe.py verify debian14
```

Only run applicable commands; report missing files, tools, or Docker access as
limitations. Syntax checks and unit tests do not prove that Debian packages build
or that runtime argument handling works. Validate package metadata, compiled
options, and executable contents; use an isolated matching Debian environment
for package installation and NRPE client/server integration tests. Distinguish
passed, failed, skipped, and unrun checks in reports.

Prefer `nrpe.py` over direct Compose commands for Docker diagnostics, workflow
sequencing, logs, and artifact-bound status. Use `python3` in command examples
on all platforms, including Windows. Use `nrpe.py test <target>` for existing
artifacts without rebuilding;
do not claim they match current code. `build.py` is a compatibility wrapper.
Keep local run reports and locks under ignored `.nrpe/`. Never use project-wide
container cleanup on interruption or silently override an existing target lock.
Require explicit confirmation or `--rebuild` before rebuilding existing outputs.
`--pull` refreshes base images; it does not prove a package's source is current.
The integration services install the package in a disposable matching Debian
container and exercise `check_nrpe` over TLS with arguments disabled and enabled.
They do not validate systemd or a complete Nagios deployment.

## Changes and commits

- Keep `master` as the default/release branch and `develop` as the integration
  branch. Never delete either branch. Do not work directly on either branch.
- Start from current `develop` on `feat/...`, `fix/...`, `refactor/...`, or
  `remove/...`. Keep work local unless the maintainer explicitly requests a push,
  PR creation or merge. This applies to develop as well as master. Handle changes
  sequentially: finish the current change and checks before starting the next.
  When requested, integrate topics into develop and promote develop to master by PR.
- Stop integration at `develop` by default. Create or merge a develop-to-master
  promotion PR only when the maintainer explicitly requests that promotion.
  General implementation or develop-merge requests do not authorize promotion.
- Delete a topic branch only after its PR merged into `develop`, and only if its
  head still matches the merged PR and no other open PR needs it. Never enable
  unrestricted automatic head-branch deletion: promotion PRs must retain develop.
- Use the existing human Git author identity for authored work. Genuine same-repository
  Dependabot PRs into develop are the maintainer-approved exception: their bot
  branches and exact official author identity may be integrated after review.
  Preserve accepted Dependabot authors when promoting develop to master.
  Do not add co-author trailers,
  AI attribution, or generated-with/by lines to commit messages. Do not rewrite
  existing history. Review dependency updates before integration; do not enable
  automatic merges. Other bot/AI identities remain prohibited.
- Inspect Git status first and preserve unrelated user changes.
- Keep changes focused on the requested task; do not import archives, rewrite
  existing documentation, or change application behavior as incidental cleanup.
- Make a separate commit for each independently reviewable change. Keep files
  that implement one inseparable change together. Stage explicit paths only.
- Follow Conventional Commits 1.0.0:
  `type(optional-scope): imperative English description`. Use types such as
  `feat`, `fix`, `docs`, `test`, `build`, or `chore`; mark breaking changes with
  `!` or a `BREAKING CHANGE:` footer when applicable.
- Use official major-version tags for external GitHub Actions (`@v5`, `@v6`,
  etc.), as explicitly selected by the maintainer. Do not replace them with
  commit SHAs. Keep package/dependency lockfiles and source integrity checks.
- Include the actual validation results and any remaining limitations in the
  handoff. Do not push commits unless requested.
- `gh-pages` is a deployment branch selected by the maintainer. Website source
  changes follow the normal topic/develop PR flow. Publish only reviewed static
  output with the human Git identity after an explicit publication request;
  never use this branch for source development or delete master/develop.
