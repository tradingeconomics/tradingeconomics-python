import os
import unittest
from unittest.mock import patch

import tradingeconomics as te
from tradingeconomics import glob

KEY_ID = "485c0abcdef1234"
KEY = KEY_ID + ":s3cr3tpart"


class TestLoginMessage(unittest.TestCase):
    """login()'s return value is shown in notebooks and logs, so it must not
    contain any part of the key."""

    def setUp(self):
        self._saved = glob.apikey

    def tearDown(self):
        glob.apikey = self._saved

    def test_key_passed_in_is_not_echoed(self):
        message = te.login(KEY)
        self.assertEqual(message, "Logged in")
        self.assertNotIn(KEY_ID, message)
        self.assertNotIn("s3cr3tpart", message)
        self.assertEqual(glob.apikey, KEY)  # the key is still stored

    def test_key_from_environment_is_not_echoed(self):
        with patch.dict(os.environ, {"apikey": KEY}):
            message = te.login()
        self.assertEqual(message, "Logged in")
        self.assertNotIn(KEY_ID, message)
        self.assertEqual(glob.apikey, KEY)

    def test_no_key(self):
        with patch.dict(os.environ, {}, clear=True):
            message = te.login()
        self.assertEqual(message, "Logged in without an API key")
        self.assertEqual(glob.apikey, "")

    def test_invalid_key_still_rejected(self):
        with self.assertRaises(te.CredentialsError):
            te.login("no-colon-here")


if __name__ == "__main__":
    unittest.main()
