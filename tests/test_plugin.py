"""Offline tests. Run: python -m unittest discover -s tests"""
import importlib.util
import json
import pathlib
import queue
import sys
import threading
import types
import unittest
from unittest import mock


def stub(name, **attrs):
    module = types.ModuleType(name)
    module.__dict__.update(attrs)
    sys.modules[name] = module


class Metadata:
    def __init__(self, title, authors):
        self.title, self.authors, self.identifiers = title, authors, {}

    def set_identifier(self, key, value):
        self.identifiers[key] = value


class Source:
    prefs = {}

    def clean_downloaded_metadata(self, mi):
        pass


for package in ('calibre', 'calibre.ebooks', 'calibre.ebooks.metadata',
                'calibre.ebooks.metadata.book', 'calibre.ebooks.metadata.sources'):
    stub(package)
stub('calibre.ebooks.metadata.book.base', Metadata=Metadata)
stub('calibre.ebooks.metadata.sources.base', Source=Source, Option=lambda *a: a)

spec = importlib.util.spec_from_file_location(
    'plugin', pathlib.Path(__file__).parents[1] / '__init__.py')
plugin = importlib.util.module_from_spec(spec)
spec.loader.exec_module(plugin)


def gallery(gallery_id=1, extra=(), title='(C99) [Circle (Artist)] Book [English]'):
    tags = [('artist', 'artist'), ('group', 'circle'), ('language', 'english'),
            ('language', 'translated'), ('category', 'doujinshi')] + list(extra)
    return {'id': gallery_id, 'title': {'english': title}, 'upload_date': 1700000000,
            'tags': [{'type': t, 'name': n} for t, n in tags]}


class HTTPError(Exception):
    def __init__(self, code):
        super().__init__('HTTP %s' % code)
        self.code = code


class ParsingTests(unittest.TestCase):
    def test_parse(self):
        book = plugin.parse_gallery(gallery())
        self.assertEqual(book['title'], '(C99) Book [English]')
        self.assertEqual(book['authors'], ['Circle (Artist)'])
        self.assertEqual(book['languages'], ['eng'])
        self.assertEqual(book['publisher'], 'Circle')
        self.assertEqual(book['pubdate'].year, 2023)

    def test_name_without_brackets(self):
        self.assertEqual(plugin.split_name('Plain Title'), (None, 'Plain Title'))

    def test_blocked_and_untagged_are_skipped(self):
        for tag in plugin.BLOCKED_TAGS:
            self.assertIsNone(plugin.parse_gallery(gallery(extra=[('tag', tag)])))
        self.assertIsNone(plugin.parse_gallery(dict(gallery(), tags=[])))

    def test_extra_tags_only_add_to_the_block_list(self):
        extra = plugin.parse_tag_list(' Big  Example , ,')
        self.assertEqual(extra, {'big example'})
        data = gallery(extra=[('tag', 'big example')])
        self.assertIsNotNone(plugin.parse_gallery(data))
        self.assertIsNone(plugin.parse_gallery(data, extra))
        for tag in plugin.BLOCKED_TAGS:
            self.assertIsNone(plugin.parse_gallery(gallery(extra=[('tag', tag)]), extra))

    def test_missing_optional_fields(self):
        data = {'id': 5, 'title': {'pretty': 'X'}, 'tags': [{'type': 'tag', 'name': 'a'}]}
        book = plugin.parse_gallery(data)
        self.assertEqual((book['authors'], book['languages'], book['pubdate']),
                         (['Unknown'], [], None))

    def test_ids_and_terms(self):
        self.assertEqual(plugin.extract_id('https://nhentai.net/g/42/'), '42')
        self.assertIsNone(plugin.extract_id('42/../x'))
        self.assertEqual(plugin.search_terms('[A] B (C).cbz'), ['[A] B (C).cbz', 'B'])
        self.assertEqual(plugin.search_terms(None), [])


class IdentifyTests(unittest.TestCase):
    def run_identify(self, responses, **kwargs):
        source, results = plugin.Nhentai(), queue.Queue()

        def get_json(path, timeout):
            for prefix, value in responses:
                if path.startswith(prefix):
                    if isinstance(value, Exception):
                        raise value
                    return json.loads(json.dumps(value))
            raise AssertionError(path)

        with mock.patch.object(source, 'get_json', get_json, create=True):
            error = source.identify(mock.Mock(), results, threading.Event(), **kwargs)
        return error, list(results.queue)

    def test_by_id_uses_fetched_title(self):
        error, found = self.run_identify(
            [('/api/v2/galleries/7', gallery(7))], identifiers={'nhentai': '7'})
        self.assertIsNone(error)
        self.assertEqual(found[0].title, '(C99) Book [English]')

    def test_exactly_limit_results_are_returned(self):
        responses = [('/api/v2/search', {'result': [{'id': i} for i in range(1, 6)]}),
                     ('/api/v2/galleries/', gallery(1))]
        self.assertEqual(len(self.run_identify(responses, title='Book')[1]), 5)

    def test_missing_id_falls_back_to_title(self):
        responses = [('/api/v2/galleries/9', HTTPError(404)),
                     ('/api/v2/search', {'result': [{'id': 1}]}),
                     ('/api/v2/galleries/1', gallery(1))]
        found = self.run_identify(responses, title='Book',
                                  identifiers={'nhentai': '9'})[1]
        self.assertEqual(found[0].identifiers['nhentai'], '1')

    def test_network_error_is_reported(self):
        error, found = self.run_identify([('/api/', HTTPError(403))], title='Book')
        self.assertIn('403', error)
        self.assertEqual(found, [])


if __name__ == '__main__':
    unittest.main()
