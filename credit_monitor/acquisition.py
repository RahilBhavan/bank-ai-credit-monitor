"""Explicit SEC acquisition boundary; no guessed contact or automatic retries."""
from pathlib import Path
from contextlib import contextmanager
import fcntl
import time
import re
import urllib.error
import urllib.request
from urllib.parse import urlsplit
from .evidence import CreditError, MAX_DOCUMENT


def validate_sec_url(url, cik=None, accession=None, filename=None):
    try:
        parsed = urlsplit(url)
        if parsed.scheme != 'https' or parsed.netloc != 'www.sec.gov' or parsed.query or parsed.fragment:
            raise ValueError()
        if not re.fullmatch(r'/Archives/edgar/data/\d+/\d{18}/[A-Za-z0-9_][A-Za-z0-9_.-]*', parsed.path):
            raise ValueError()
        if cik is not None:
            expected = f'/Archives/edgar/data/{int(cik)}/{accession.replace("-", "")}/{filename}'
            if parsed.path != expected:
                raise ValueError()
    except (ValueError, TypeError, AttributeError):
        raise CreditError('invalid_source_url', 'Expected matching HTTPS SEC original accession/document URL')
    return url


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise CreditError('redirect_denied', 'SEC redirects require explicit review; no destination followed')


@contextmanager
def acquisition_slot():
    # All fetch commands in this project coordinate; other hosts/projects remain external capacity.
    path = Path(__file__).resolve().parents[1] / 'artifacts/acquisition-rate.lock'
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a+') as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        handle.seek(0)
        previous = handle.read().strip()
        if previous:
            time.sleep(max(0, min(0.5, 0.5 - (time.time()-float(previous)))))
        try:
            yield
        finally:
            handle.seek(0)
            handle.truncate()
            handle.write(str(time.time()))
            handle.flush()


def fetch(url, destination, user_agent):
    validate_sec_url(url)
    if not user_agent or len(user_agent) > 300 or '\n' in user_agent or '\r' in user_agent or not re.search(r'[^\s@]+@[^\s@]+\.[^\s@]+', user_agent):
        raise CreditError('contact_required', 'Provide an actual operator contact email in --user-agent; none is inferred')
    destination = Path(destination)
    if destination.exists():
        raise CreditError('destination_exists', 'Acquisition never replaces a local file')
    request = urllib.request.Request(url, headers={'User-Agent': user_agent, 'Accept-Encoding': 'identity'})
    try:
        with acquisition_slot(), urllib.request.build_opener(NoRedirect()).open(request, timeout=30) as response:
            if response.headers.get('Content-Encoding', 'identity') != 'identity':
                raise CreditError('unsupported_encoding', 'Compressed network response not accepted')
            if response.headers.get_content_type() not in {'text/html', 'text/plain', 'application/xhtml+xml'}:
                raise CreditError('invalid_content_type', 'Expected SEC HTML/text')
            raw = response.read(MAX_DOCUMENT + 1)
    except urllib.error.HTTPError as exc:
        raise CreditError('acquisition_denied', f'SEC HTTP {exc.code}; no retry or evasion performed')
    except urllib.error.URLError:
        raise CreditError('acquisition_unavailable', 'SEC request failed; import or retry only after resolution')
    if not raw or len(raw) > MAX_DOCUMENT:
        raise CreditError('input_too_large', 'Empty or oversized SEC response')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open('xb') as handle:
        handle.write(raw)
    return {'status': 'captured', 'path': str(destination), 'representation': 'html', 'bytes': len(raw),
            'warning': 'Create a reviewed import manifest; download alone is not verified source identity'}
