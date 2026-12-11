#!/usr/bin/env python3
"""Select the signed source RPM candidate for the current stable Icinga release."""

from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys


class SourceLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            href = dict(attrs).get('href')
            if href:
                self.links.append(href)


def select_source(release, index, distribution):
    tag = release.get('tag_name', '')
    if (release.get('draft') is not False or release.get('prerelease') is not False
            or not isinstance(tag, str) or not re.fullmatch(r'v[0-9]+\.[0-9]+\.[0-9]+', tag)):
        raise ValueError('Expected a stable Icinga release with a numeric version')
    version = tag[1:]
    links = SourceLinks()
    links.feed(index)
    filename_pattern = re.compile(
        rf'icinga2-{re.escape(version)}-([1-9][0-9]*)\.{re.escape(distribution)}\.src\.rpm'
    )
    candidates = []
    for href in links.links:
        match = filename_pattern.fullmatch(href)
        if match:
            candidates.append((int(match[1]), href))
    if not candidates:
        raise ValueError(f'No public {distribution} source RPM for stable Icinga {version}')
    revision, filename = max(candidates)
    return version, f'{revision}.{distribution}', filename


if __name__ == '__main__':
    release_file, index_file, distribution = sys.argv[1:]
    try:
        release = json.loads(Path(release_file).read_text(encoding='utf-8'))
        index = Path(index_file).read_text(encoding='utf-8')
        print(*select_source(release, index, distribution))
    except (ValueError, OSError) as exc:
        sys.exit(f'Icinga source selection failed: {exc}')
