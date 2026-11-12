"""Input validation, immutable representations and conservative temporal eligibility."""
from datetime import date, datetime, time, timezone
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from zoneinfo import ZoneInfo

MAX_DOCUMENT = 16 * 1024 * 1024
PARSER_VERSION = 'credit-text-0.1'


class CreditError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False)


def fingerprint(value):
    return sha256(canonical(value).encode()).hexdigest()


def timestamp(value):
    try:
        result = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except (ValueError, TypeError, AttributeError):
        raise CreditError('invalid_timestamp', 'Use an ISO timestamp including timezone')
    if result.tzinfo is None or result.utcoffset() is None:
        raise CreditError('invalid_timestamp', 'Timestamp needs explicit timezone')
    return result.astimezone(timezone.utc)


def now():
    return datetime.now(timezone.utc).isoformat()


def local_file(base, value):
    if not isinstance(value, str) or not value or Path(value).is_absolute():
        raise CreditError('unsafe_path', 'Expected a relative file within the import directory')
    path = (base / value).resolve()
    if not path.is_relative_to(base.resolve()):
        raise CreditError('unsafe_path', 'Import path escapes its directory')
    return path


def read_json(path, limit=2 * 1024 * 1024):
    if path.stat().st_size > limit:
        raise CreditError('input_too_large', 'JSON input exceeds byte limit')
    try:
        def unique(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise ValueError('duplicate key')
                result[key] = value
            return result
        return json.loads(path.read_text(), object_pairs_hook=unique,
                          parse_constant=lambda _: (_ for _ in ()).throw(ValueError('nonfinite')))
    except (ValueError, UnicodeError):
        raise CreditError('invalid_json', 'Invalid JSON or duplicate fields')


def validate_manifest(value):
    try:
        if set(value) != {'schema_version', 'issuer', 'family_id', 'currency', 'documents'} or value['schema_version'] != '0.1':
            raise ValueError('Unknown manifest fields/version')
        issuer = value['issuer']
        if set(issuer) != {'cik', 'legal_name'} or not re.fullmatch(r'\d{10}', issuer['cik']) or not issuer['legal_name'].strip():
            raise ValueError('Expected canonical issuer CIK and legal name')
        if value['currency'] != 'USD':
            raise ValueError('Only explicitly declared USD agreement scope is supported')
        if not re.fullmatch(r'[A-Za-z0-9:_-]{1,100}', value['family_id']):
            raise ValueError('Invalid agreement family ID')
        if not 1 <= len(value['documents']) <= 100:
            raise ValueError('Expected 1–100 documents')
        required = {'accession', 'filename', 'source_url', 'path', 'sha256', 'representation', 'role',
                    'filed_date', 'captured_at', 'source_kind', 'coverage', 'predecessors', 'report_period',
                    'event_date', 'availability_basis'}
        seen = set()
        from .acquisition import validate_sec_url
        for doc in value['documents']:
            if set(doc) != required or not re.fullmatch(r'\d{10}-\d{2}-\d{6}', doc['accession']):
                raise ValueError('Invalid document fields/accession')
            if not re.fullmatch(r'[A-Za-z0-9_.-]{1,200}', doc['filename']):
                raise ValueError('Invalid original filename')
            validate_sec_url(doc['source_url'], issuer['cik'], doc['accession'], doc['filename'])
            if not re.fullmatch('[a-f0-9]{64}', doc['sha256']):
                raise ValueError('Invalid SHA-256')
            if doc['representation'] not in {'html', 'text', 'web_text_excerpt', 'synthetic_html'}:
                raise ValueError('Unsupported representation')
            if doc['source_kind'] not in {'real_source', 'synthetic'}:
                raise ValueError('Invalid source kind')
            if doc['representation'] == 'synthetic_html' and doc['source_kind'] != 'synthetic':
                raise ValueError('Synthetic HTML must be labeled synthetic')
            if doc['role'] not in {'predecessor', 'amendment', 'corroboration', 'metadata'}:
                raise ValueError('Invalid document role')
            if doc['coverage'] not in {'complete_document', 'excerpt'}:
                raise ValueError('Invalid source coverage')
            if doc['representation'] == 'web_text_excerpt' and doc['coverage'] != 'excerpt':
                raise ValueError('A web excerpt cannot claim full-document coverage')
            if doc['availability_basis'] != 'filing_date_conservative':
                raise ValueError('Only conservative date-based availability implemented in S1')
            date.fromisoformat(doc['filed_date'])
            timestamp(doc['captured_at'])
            for field in ['report_period', 'event_date']:
                if doc[field] is not None:
                    date.fromisoformat(doc[field])
            if not isinstance(doc['predecessors'], list) or len(doc['predecessors']) > 20:
                raise ValueError('Invalid predecessor list')
            if any(not isinstance(p, str) or not re.fullmatch(r'\d{10}-\d{2}-\d{6}', p) for p in doc['predecessors']):
                raise ValueError('Invalid predecessor accession')
            if doc['accession'] in doc['predecessors']:
                raise ValueError('Self predecessor')
            key = (doc['accession'], doc['filename'])
            if key in seen:
                raise ValueError('Duplicate document in manifest')
            seen.add(key)
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        raise CreditError('invalid_manifest', str(exc))
    return value


class InertParser(HTMLParser):
    """Text-only HTML with deletion/insertion markers; no executable HTML output."""
    VOID = {'br', 'hr', 'img', 'input', 'meta', 'link', 'wbr', 'area', 'base', 'col', 'embed', 'param', 'source', 'track'}
    BLOCK = {'p', 'div', 'br', 'tr', 'li', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'section', 'table'}
    SKIP = {'script', 'style', 'template', 'noscript', 'head'}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.parts = []
        self.problems = []

    def suppressed(self):
        return any(skip for _, skip in self.stack)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        style = re.sub(r'\s+', '', attrs.get('style', '')).lower()
        skip = tag in self.SKIP or 'hidden' in attrs or attrs.get('aria-hidden') == 'true' or 'display:none' in style or 'visibility:hidden' in style
        if tag not in self.VOID:
            self.stack.append((tag, skip))
        if not self.suppressed() and not skip:
            if tag in self.BLOCK:
                self.parts.append('\n')
            if tag in {'td', 'th'}:
                self.parts.append(' | ')
            if tag in {'s', 'strike', 'del'}:
                self.parts.append('~~')
            if tag in {'ins', 'u'}:
                self.parts.append('++')

    def handle_endtag(self, tag):
        if not self.suppressed():
            if tag in {'s', 'strike', 'del'}:
                self.parts.append('~~')
            if tag in {'ins', 'u'}:
                self.parts.append('++')
            if tag in self.BLOCK:
                self.parts.append('\n')
        found = next((i for i in range(len(self.stack)-1, -1, -1) if self.stack[i][0] == tag), None)
        if found is not None:
            if tag in {'del', 's', 'strike', 'ins', 'u'} and found != len(self.stack)-1:
                self.problems.append('malformed_redline_nesting')
            del self.stack[found:]
        elif tag in {'del', 's', 'strike', 'ins', 'u'}:
            self.problems.append('unmatched_redline_tag')

    def handle_data(self, data):
        if not self.suppressed():
            self.parts.append(data)


def normalize(raw, representation):
    problems = []
    try:
        text = raw.decode('utf-8-sig')
    except UnicodeDecodeError:
        return '', ['unsupported_encoding']
    if '\x00' in text:
        return '', ['nul_in_document']
    if representation in {'html', 'synthetic_html'}:
        parser = InertParser()
        parser.feed(text)
        parser.close()
        text = ''.join(parser.parts)
        problems.extend(parser.problems)
        if any(tag in {'del', 's', 'strike', 'ins', 'u'} for tag, _ in parser.stack):
            problems.append('unclosed_redline')
    text = '\n'.join(re.sub(r'[^\S\n]+', ' ', line).strip() for line in text.splitlines())
    text = re.sub(r'\n{3,}', '\n\n', text).strip()
    if not text:
        problems.append('no_visible_text')
    if text.count('~~') % 2 or text.count('++') % 2:
        problems.append('unbalanced_redline')
    return text, sorted(set(problems))


def availability(doc):
    # Source date has second precision; this is a conservative reconstruction, not dissemination proof.
    local = datetime.combine(date.fromisoformat(doc['filed_date']), time(23, 59, 59), ZoneInfo('America/New_York'))
    return local.astimezone(timezone.utc)


def eligible(doc, cutoff, mode):
    if availability(doc) > cutoff:
        return False, 'filed_after_cutoff'
    if mode == 'system_known' and timestamp(doc['captured_at']) > cutoff:
        return False, 'captured_after_cutoff'
    return True, None
