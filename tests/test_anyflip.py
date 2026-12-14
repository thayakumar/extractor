import unittest
from unittest.mock import patch
from api import config, proxy

BASE = 'https://online.anyflip.com/owner/book'
PAGE = BASE + '/files/large/1.webp'


class AnyFlip(unittest.TestCase):
    def test_book(self):
        self.assertEqual(config._parse_url('https://anyflip.com/owner/book/mobile/index.html'), BASE)
        fixture = config._extract_json('var htmlConfig={"bookConfig":"encoded","fliphtml5_pages":[{"n":["1.webp"]}]};')
        self.assertEqual(config._resolve_pages(fixture, BASE), [PAGE])
        self.assertEqual(proxy._fallback_url(PAGE), BASE+'/files/mobile/1.jpg')

    def test_limits(self):
        self.assertIsNone(config._parse_url('https://other.example/owner/book'))
        self.assertRaises(ValueError, config._resolve_pages, {'pageCount':301}, BASE)
        self.assertRaises(ValueError, proxy._try_fetch, BASE+'/other/1.webp')

    @patch('http.client.HTTPSConnection')
    def test_image(self, connection):
        response = connection.return_value.getresponse.return_value
        response.status = 200
        response.getheader.return_value = 'image/webp'
        response.read.return_value = b'fixture'
        self.assertEqual(proxy._try_fetch(PAGE), (b'fixture','image/webp'))
        response.status = 302
        self.assertRaises(ValueError, proxy._try_fetch, PAGE)
        response.status = 200
        response.read.return_value = bytes(4194305)
        self.assertRaises(ValueError, proxy._try_fetch, PAGE)
