import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from common import date_or_none, source_for_url
from scan import find_candidates
from send_digest import active, markup

SOURCE = {'id': 'example', 'name': 'Example', 'homepage': 'https://www.example.com/', 'scan_url': 'https://www.example.com/'}


class ToolsTests(unittest.TestCase):
    def test_official_domain_only(self):
        self.assertTrue(source_for_url('https://example.com/offers', SOURCE))
        self.assertTrue(source_for_url('https://shop.example.com/sale', SOURCE))
        self.assertFalse(source_for_url('https://example.com.evil.test/sale', SOURCE))
        self.assertFalse(source_for_url('http://example.com/sale', SOURCE))

    def test_discovery_deduplicates_and_rejects_external(self):
        text = '''<a href="/sale">Season sale</a><a href="/sale">Sale</a><a href="https://evil.test/offer">Free offer</a><a href="/about">About us</a>'''
        found = find_candidates(SOURCE, text, 'https://www.example.com/')
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]['url'], 'https://www.example.com/sale')

    def test_offers_listing_finds_product_links(self):
        text = '<a href="/product-category/offers">Offers</a><a href="/product/face-wash">Face Wash</a><a href="/about">About</a>'
        found = find_candidates(SOURCE, text, 'https://www.example.com/product-category/offers', offer_listing=True)
        self.assertEqual([x['url'] for x in found], ['https://www.example.com/product/face-wash'])

    def test_dates(self):
        self.assertEqual(date_or_none('2026-10-12').isoformat(), '2026-10-12')
        with self.assertRaises(ValueError): date_or_none('12/10/2026')

    def test_unknown_expiry_times_out(self):
        now = datetime.now(timezone.utc)
        deal = {'verified_at': (now - timedelta(hours=49)).isoformat(), 'expires_at': None}
        self.assertFalse(active(deal, now))
        deal['verified_at'] = now.isoformat()
        self.assertTrue(active(deal, now))

    def test_email_escapes_brand_and_has_unsubscribe(self):
        deal = {'brand': '<unsafe>', 'title': '50% <offer>', 'url': 'https://example.com/?q="hi"', 'code': '', 'expires_at': None, 'details': ''}
        body = markup([deal], 'https://example.com/')
        self.assertIn('&lt;unsafe&gt;', body)
        self.assertIn('{{ unsubscribe }}', body)
        self.assertNotIn('<unsafe>', body)


if __name__ == '__main__': unittest.main()
