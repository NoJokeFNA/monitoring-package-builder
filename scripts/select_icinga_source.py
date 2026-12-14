#!/usr/bin/env python3
"""Fetch and identify the source RPM for the current stable Icinga release."""

import argparse
from email.utils import parsedate_to_datetime
import hashlib
from html.parser import HTMLParser
from http.client import IncompleteRead
import json
from pathlib import Path
import re
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


RELEASE_API = 'https://api.github.com/repos/Icinga/icinga2/releases/latest'
SOURCE_INDEX = 'https://packages.icinga.com/fedora/44/release/src/icinga2/'
SIGNING_KEY = 'https://packages.icinga.com/icinga.key'
MAX_RETRY_DELAY = 60
TRANSIENT_STATUS = {408, 429, 500, 502, 503, 504, 522, 524}


class HTTPSRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urlsplit(newurl).scheme != 'https':
            raise ValueError('Refusing to follow a non-HTTPS redirect')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def retry_delay(error, github, attempt):
    headers = error.headers
    primary_limit = github and headers.get('X-RateLimit-Remaining') == '0'
    retry_after = headers.get('Retry-After', '')
    secondary_limit = (github and error.code == 403 and not primary_limit
                       and (retry_after or b'secondary rate limit' in error.read(4096).lower()))
    if error.code not in TRANSIENT_STATUS and not (error.code == 403 and (primary_limit or secondary_limit)):
        return None

    delays = [2 ** attempt]
    if retry_after.isdecimal():
        delays.append(int(retry_after))
    elif retry_after:
        try:
            delays.append(int(parsedate_to_datetime(retry_after).timestamp() - time.time()) + 1)
        except (ValueError, OverflowError):
            return None
    elif secondary_limit or (github and error.code == 429):
        delays.append(60)
    if primary_limit:
        reset = headers.get('X-RateLimit-Reset', '')
        if not reset.isdecimal():
            return None
        delays.append(int(reset) - int(time.time()) + 1)
    delay = max(delays)
    return delay if delay <= MAX_RETRY_DELAY else None


def download(step, url):
    host = urlsplit(url).hostname
    github = host == 'api.github.com'
    request = Request(url, headers={'User-Agent': 'monitoring-package-builder'})
    opener = build_opener(HTTPSRedirectHandler())
    for attempt in range(3):
        try:
            with opener.open(request, timeout=30) as response:
                print(f'{step} ({host}): HTTP {response.status}', file=sys.stderr)
                return response.read()
        except HTTPError as error:
            with error:
                headers = ('Retry-After', 'X-RateLimit-Remaining', 'X-RateLimit-Reset')
                details = ' '.join(f'{name}={error.headers[name].strip()}' for name in headers
                                   if error.headers.get(name, '').strip().isdecimal())
                message = f'{step} ({host}): HTTP {error.code}'
                if details:
                    message += f' ({details})'
                delay = retry_delay(error, github, attempt) if attempt < 2 else None
        except (URLError, ConnectionError, TimeoutError, IncompleteRead) as error:
            reason = error.reason if isinstance(error, URLError) else error
            message = f'{step} ({host}): {reason}'
            delay = 2 ** attempt if attempt < 2 and isinstance(
                reason, (ConnectionError, TimeoutError, IncompleteRead)) else None
        if delay is None:
            raise ValueError(message)
        print(f'{message}; retrying in {delay}s', file=sys.stderr)
        time.sleep(delay)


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


def fetch(destination):
    release = json.loads(download('Icinga latest release', RELEASE_API))
    index = download('Icinga source index', SOURCE_INDEX).decode('utf-8')
    selection = select_source(release, index, 'fc44')
    source = download('Icinga source RPM', SOURCE_INDEX + selection[2])
    key = download('Icinga signing key', SIGNING_KEY)
    destination.mkdir(parents=True, exist_ok=True)
    (destination / 'source.rpm').write_bytes(source)
    (destination / 'selection.txt').write_text(' '.join(selection) + '\n', encoding='ascii')
    (destination / 'icinga.key').write_bytes(key)
    return hashlib.sha256(source).hexdigest()


def verify(directory, expected_sha256):
    source = (directory / 'source.rpm').read_bytes()
    if hashlib.sha256(source).hexdigest() != expected_sha256:
        raise ValueError('Icinga source RPM SHA-256 does not match the selected input')
    selection = (directory / 'selection.txt').read_text(encoding='ascii').split()
    if len(selection) != 3:
        raise ValueError('Invalid Icinga source selection')
    version, release, filename = selection
    if (not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+', version)
            or not re.fullmatch(r'[1-9][0-9]*\.fc44', release)
            or filename != f'icinga2-{version}-{release}.src.rpm'):
        raise ValueError('Invalid Icinga source selection')
    return selection


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command')
    fetch_parser = commands.add_parser('fetch')
    fetch_parser.add_argument('directory', type=Path)
    verify_parser = commands.add_parser('verify')
    verify_parser.add_argument('directory', type=Path)
    verify_parser.add_argument('sha256')
    args = parser.parse_args()
    try:
        if args.command == 'fetch':
            print(fetch(args.directory))
        elif args.command == 'verify':
            print(*verify(args.directory, args.sha256))
        else:
            parser.error('specify fetch or verify')
    except (ValueError, OSError) as exc:
        sys.exit(f'Icinga source selection failed: {exc}')
