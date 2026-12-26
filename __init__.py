# -*- coding: utf-8 -*-
"""Calibre metadata source plugin for nhentai.net (API v2)."""
from __future__ import absolute_import, division, print_function, unicode_literals

import json
import re
from datetime import datetime, timezone
from urllib.parse import quote_plus

from calibre.ebooks.metadata.book.base import Metadata
from calibre.ebooks.metadata.sources.base import Option, Source

__license__ = 'MIT'

# Always blocked. The user's own list in the settings only adds to this.
BLOCKED_TAGS = frozenset(['lolicon', 'shotacon'])

LANGUAGES = {
    'english': 'eng',
    'japanese': 'jpn',
    'chinese': 'zho',
    'indonesian': 'ind',
    'korean': 'kor',
    'spanish': 'spa',
}

# "(Event) [Circle (Artist)] Title"
TITLE_PATTERN = re.compile(r'^\s*(\([^)]*\))?\s*\[([^\]]+)\]\s*(.+)$')


def split_name(full_name):
    """Return (author or None, title). Keeps the whole name if it doesn't match."""
    full_name = (full_name or '').strip()
    match = TITLE_PATTERN.match(full_name)
    if not match:
        return None, full_name
    prefix, author, title = match.groups()
    return author.strip(), ' '.join(p for p in (prefix, title.strip()) if p)


def get_authors(author, artists):
    """Title author first, then any artists it does not already mention."""
    authors = [author.strip()] if author and author.strip() else []
    blob = ' '.join(authors).lower()
    for artist in (a.strip() for a in artists):
        if artist and not re.search(r'(?<!\w)%s(?!\w)' % re.escape(artist.lower()), blob):
            authors.append(artist)
    return authors or ['Unknown']


def group_tags(tags):
    grouped = {}
    for tag in tags or []:
        kind, name = tag.get('type'), (tag.get('name') or '').strip()
        if kind and name:
            grouped.setdefault(kind, []).append(name)
    return grouped


def parse_tag_list(value):
    """"Tag One, tag two" -> {"tag one", "tag two"}"""
    cleaned = (' '.join(t.replace('"', ' ').split()).lower()
               for t in (value or '').split(','))
    return frozenset(t for t in cleaned if t)


def is_blocked(tags, extra=frozenset()):
    """Fails closed: a gallery without readable tags cannot be checked."""
    names = {(t.get('name') or '').strip().lower() for t in tags or []}
    names.discard('')
    return not names or bool(names & (BLOCKED_TAGS | extra))


def parse_date(value):
    try:
        if isinstance(value, (int, float)):
            return datetime.fromtimestamp(value, timezone.utc)
        if value:
            return datetime.strptime(value[:10], '%Y-%m-%d').replace(tzinfo=timezone.utc)
    except (ValueError, OverflowError, OSError, TypeError):
        pass
    return None


def parse_gallery(data, extra=frozenset()):
    """API gallery object -> plain dict, or None if unusable or blocked."""
    tags = data.get('tags')
    if is_blocked(tags, extra):
        return None

    titles = data.get('title')
    if not isinstance(titles, dict):
        titles = {'english': data.get('english_title') or titles,
                  'japanese': data.get('japanese_title')}
    name = titles.get('english') or titles.get('pretty') or titles.get('japanese')
    if not name or not data.get('id'):
        return None

    author, title = split_name(name)
    grouped = group_tags(tags)
    book_tags = []
    for kind in ('parody', 'character', 'tag', 'category'):
        book_tags.extend(t for t in grouped.get(kind, []) if t not in book_tags)

    return {
        'id': str(data['id']),
        'title': title,
        'authors': get_authors(author, grouped.get('artist', [])),
        'publisher': ', '.join(grouped.get('group', [])).title() or None,
        'pubdate': parse_date(data.get('upload_date')),
        # "translated" and "rewrite" are not languages, so they are skipped.
        'languages': [LANGUAGES[n.lower()] for n in grouped.get('language', [])
                      if n.lower() in LANGUAGES],
        'tags': book_tags,
    }


def search_terms(title):
    """The title as given, then without [..] / (..) blocks and file extension."""
    full = ' '.join((title or '').replace('"', ' ').split())
    bare = re.sub(r'\.(cbz|cbr|zip|pdf|epub)$', '', full, flags=re.I)
    bare = re.sub(r'\[[^\]]*\]|\([^)]*\)|\{[^}]*\}', ' ', bare)
    bare = ' '.join(bare.split())
    terms = []
    for term in (full, bare):
        if term and term.lower() != 'unknown' and term not in terms:
            terms.append(term)
    return terms


def extract_id(value):
    """Accept "123456" or a gallery URL."""
    match = re.match(r'^\s*(?:https?://(?:www\.)?nhentai\.net/g/)?(\d+)/?\s*$', value or '')
    return match.group(1) if match else None


class Nhentai(Source):

    name = 'nhentai.net'
    description = 'Download metadata from nhentai.net by title or gallery ID (18+)'
    author = 'baduserrr'
    version = (2, 0, 0)
    minimum_calibre_version = (5, 0, 0)

    capabilities = frozenset(['identify'])
    touched_fields = frozenset([
        'title', 'authors', 'identifier:nhentai', 'publisher',
        'pubdate', 'tags', 'languages'])
    supports_gzip_transfer_encoding = True

    options = (
        Option('max_results', 'number', 5, 'Maximum results',
               'Galleries to fetch per title search (1 to 10).'),
        Option('api_key', 'string', '', 'API key (optional)',
               'Personal nhentai API key, only needed if you get rate limited.'),
        Option('extra_blocked_tags', 'string', '', 'Also block these tags',
               'Comma separated. Galleries with any of these are skipped.'),
    )

    ID_NAME = 'nhentai'
    BASE_URL = 'https://nhentai.net'

    # Calibre integration ------------------------------------------------
    def get_book_url(self, identifiers):
        gallery_id = extract_id(identifiers.get(self.ID_NAME))
        if gallery_id:
            return (self.ID_NAME, gallery_id, '%s/g/%s/' % (self.BASE_URL, gallery_id))

    def id_from_url(self, url):
        match = re.match(r'https?://(?:www\.)?nhentai\.net/g/(\d+)', url or '')
        if match:
            return (self.ID_NAME, match.group(1))

    def identify_results_keygen(self, title=None, authors=None, identifiers={}):
        return lambda mi: getattr(mi, 'source_relevance', 0)

    def extra_blocked(self):
        return parse_tag_list(self.prefs.get('extra_blocked_tags'))

    # Network ------------------------------------------------------------
    def get_json(self, path, timeout):
        browser = self.browser
        headers = [('User-Agent', 'calibre-nhentai-plugin/%d.%d.%d' % self.version),
                   ('Accept', 'application/json')]
        key = (self.prefs.get('api_key') or '').strip()
        if key:
            headers.append(('Authorization', 'Key ' + key))
        browser.addheaders = headers
        raw = browser.open_novisit(self.BASE_URL + path, timeout=timeout).read()
        return json.loads(raw.decode('utf-8'))

    def search(self, term, timeout):
        excluded = ' '.join('-tag:"%s"' % t
                            for t in sorted(BLOCKED_TAGS | self.extra_blocked()))
        query = quote_plus('%s %s' % (term, excluded))
        data = self.get_json('/api/v2/search?query=%s&page=1' % query, timeout)
        return [str(r['id']) for r in data.get('result', []) if r.get('id')]

    def find_ids(self, log, abort, title, limit, timeout):
        for term in search_terms(title):
            if abort.is_set():
                break
            ids = self.search(term, timeout)
            if len(ids) > limit:
                # Too broad: prefer exact phrase matches when there are any.
                ids = self.search('"%s"' % term, timeout) or ids
            if ids:
                return ids[:limit]
            log.info('No search results for: %s' % term)
        return []

    def fetch(self, log, gallery_id, timeout):
        data = self.get_json('/api/v2/galleries/%s' % gallery_id, timeout)
        book = parse_gallery(data, self.extra_blocked())
        if book is None:
            log.info('Skipped gallery %s (blocked or missing data)' % gallery_id)
        return book

    def to_metadata(self, book, relevance):
        mi = Metadata(book['title'], book['authors'])
        mi.set_identifier(self.ID_NAME, book['id'])
        mi.publisher = book['publisher']
        mi.pubdate = book['pubdate']
        mi.languages = book['languages']
        mi.tags = book['tags']
        mi.source_relevance = relevance
        self.clean_downloaded_metadata(mi)
        return mi

    # Entry point --------------------------------------------------------
    def identify(self, log, result_queue, abort, title=None, authors=None,
                 identifiers={}, timeout=30):
        try:
            limit = max(1, min(10, int(self.prefs.get('max_results', 5))))
        except (TypeError, ValueError):
            limit = 5

        gallery_id = extract_id(identifiers.get(self.ID_NAME))
        if gallery_id:
            try:
                book = self.fetch(log, gallery_id, timeout)
            except Exception as err:
                log.exception('Could not fetch gallery %s' % gallery_id)
                if getattr(err, 'code', None) != 404:
                    return 'nhentai request failed: %s' % err
            else:
                # A known ID is never replaced by a title guess.
                if book:
                    result_queue.put(self.to_metadata(book, 0))
                return None

        try:
            ids = self.find_ids(log, abort, title, limit, timeout)
        except Exception as err:
            log.exception('Search failed')
            return 'nhentai search failed: %s' % err

        error, found = None, 0
        for relevance, found_id in enumerate(ids):
            if abort.is_set():
                break
            try:
                book = self.fetch(log, found_id, timeout)
                if book:
                    result_queue.put(self.to_metadata(book, relevance))
                    found += 1
            except Exception as err:
                log.exception('Could not fetch gallery %s' % found_id)
                error = 'nhentai request failed: %s' % err
                if getattr(err, 'code', None) == 429:
                    break
        return None if found else error
