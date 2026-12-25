"""Run from this folder: python -m unittest"""
import os
import re
import tempfile
import unittest

_tmp = tempfile.TemporaryDirectory()
os.environ['CHAINGUARD_DB_PATH'] = os.path.join(_tmp.name, 'test.db')

import app as chainguard  # noqa: E402  (the database path must be set first)

TOO_BIG = '9' * 20  # larger than a SQLite integer can hold


class IdLookupTest(unittest.TestCase):
    def setUp(self):
        self.client = chainguard.app.test_client()

    def search_ids(self, term):
        response = self.client.get('/api/search', query_string={'q': term})
        self.assertEqual(response.status_code, 200)
        return [r['id'] for r in response.get_json()['results'] if r['type'] == 'evidence']

    def test_search_by_evidence_number(self):
        self.assertIn(7, self.search_ids('7'))
        self.assertIn(7, self.search_ids('#7'))

    def test_search_survives_numbers_that_are_not_ids(self):
        self.assertEqual(self.search_ids('²'), [])
        self.assertEqual(self.search_ids(TOO_BIG), [])

    def test_page_ids_too_big_for_the_database_are_not_found(self):
        self.assertEqual(self.client.get(f'/cases/{TOO_BIG}').status_code, 404)
        self.assertEqual(self.client.get(f'/evidence/{TOO_BIG}').status_code, 404)

    def test_unknown_ids_still_go_back_to_the_list(self):
        for path, target in (('/cases/999', '/cases'), ('/evidence/999', '/evidence')):
            response = self.client.get(path)
            self.assertEqual((response.status_code, response.location), (302, target))


class ChainBannerTest(unittest.TestCase):
    def banner(self, evidence_id):
        page = chainguard.app.test_client().get(f'/evidence/{evidence_id}').get_data(as_text=True)
        line = next(line for line in page.splitlines() if 'custody records verified' in line)
        return re.sub(r'<[^>]+>', '', line)

    def test_unsealed_handoff_is_reported(self):
        # Evidence 6 has a pending transfer that is not sealed yet.
        self.assertIn('no gaps · 1 unsealed handoff', self.banner(6))

    def test_fully_sealed_chain_says_so(self):
        self.assertIn('no gaps · no unsealed handoffs', self.banner(1))


if __name__ == '__main__':
    unittest.main()
