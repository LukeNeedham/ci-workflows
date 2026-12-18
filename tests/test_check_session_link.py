"""Tests for check_session_link.py. Run: python3 -m unittest discover -s tests"""

import os
import unittest
from unittest import mock

import _paths  # noqa: F401
import check_session_link as c

LINK = "https://claude.ai/code/session_011Hqj24rfvWpU8LjzRtAgNV"


class CheckSessionLinkTest(unittest.TestCase):
    def test_a_description_with_the_link_passes(self):
        self.assertTrue(c.has_session_link(f"📦 Open\n\nDoes a thing.\n\n{LINK}"))
        self.assertTrue(c.has_session_link(f"see ({LINK})"))

    def test_a_description_without_it_fails(self):
        self.assertFalse(c.has_session_link(None))
        self.assertFalse(c.has_session_link(""))
        self.assertFalse(c.has_session_link("Does a thing."))
        self.assertFalse(c.has_session_link("https://claude.ai/code/new?repo=o%2Fr"))
        self.assertFalse(c.has_session_link("https://claude.ai/code/session_"))

    def test_main_exits_with_the_result(self):
        with mock.patch.dict(os.environ, {"PR_BODY": LINK}):
            self.assertEqual(0, c.main())
        with mock.patch.dict(os.environ, {"PR_BODY": "nothing"}):
            self.assertEqual(1, c.main())
        with mock.patch.dict(os.environ):
            os.environ.pop("PR_BODY", None)
            self.assertEqual(1, c.main())


if __name__ == "__main__":
    unittest.main()
