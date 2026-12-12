"""Distribution targets and public archive names for Icinga packages."""

STACK_PLATFORMS = {
    'oraclelinux8': (8, 'ol8', 'Oracle Linux 8'),
    'oraclelinux9': (9, 'ol9', 'Oracle Linux 9'),
    'oraclelinux10': (10, 'ol10', 'Oracle Linux 10'),
    'almalinux9': (9, 'almalinux9', 'AlmaLinux 9'),
    'almalinux10': (10, 'almalinux10', 'AlmaLinux 10'),
    'rocky9': (9, 'rocky9', 'Rocky Linux 9'),
    'rocky10': (10, 'rocky10', 'Rocky Linux 10'),
}
STACK_ARCHIVES = {
    'icinga-stack-' + platform: f'icinga-stack-{slug}-x86_64.zip'
    for platform, (_, slug, _) in STACK_PLATFORMS.items()
}
ARCH_WEB_TARGET = 'icinga-web-arch'
ARCH_WEB_ARCHIVE = 'icinga-web-arch-x86_64.zip'
ICINGA_ARCHIVES = STACK_ARCHIVES | {ARCH_WEB_TARGET: ARCH_WEB_ARCHIVE}
