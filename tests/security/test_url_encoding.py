"""
Values placed in the URL path must be encoded, so that characters such as
"?", "#", "/" or ".." cannot change which endpoint is called or add query
parameters. ":" and "," stay literal, because the API expects them
(e.g. "msft:us", "assets,debt").
"""

import unittest
from unittest.mock import patch

import tradingeconomics as te

HOSTILE = "x/../../markets?c=1#frag"


class URLEncodingTestCase(unittest.TestCase):
    def url_for(self, module, call):
        """Run call with dataRequest mocked in module; return the URL it built."""
        with patch(f"tradingeconomics.{module}.fn.dataRequest", return_value=[{"ok": 1}]) as dr:
            call()
        dr.assert_called_once()
        args, kwargs = dr.call_args
        return kwargs.get("api_request", args[0] if args else None)

    def assert_contained(self, url, prefix):
        """The hostile value stayed inside one path segment after prefix."""
        self.assertTrue(url.startswith(prefix), url)
        rest = url[len(prefix):]
        for ch in "?#/":
            self.assertNotIn(ch, rest, f"{ch!r} not encoded in {url}")


class TestHostileValuesAreEncoded(URLEncodingTestCase):

    def test_financials_category(self):
        url = self.url_for("financials", lambda: te.getFinancialsDataByCategory(category=HOSTILE))
        self.assert_contained(url, "/financials/category/")

    def test_earnings_symbols(self):
        url = self.url_for("earnings", lambda: te.getEarnings(symbols=HOSTILE))
        self.assert_contained(url, "/earnings-revenues/symbol/")

    def test_earnings_index(self):
        url = self.url_for("earnings", lambda: te.getEarnings(index=HOSTILE))
        self.assert_contained(url, "/earnings-revenues/index/")

    def test_historical_ratings_dates(self):
        url = self.url_for("historical", lambda: te.getHistoricalRatings(
            country="United States", initDate=HOSTILE))
        self.assert_contained(url, "/ratings/historical/united%20states/")

        url = self.url_for("historical", lambda: te.getHistoricalRatings(
            country="United States", initDate="2011-01-01", endDate=HOSTILE))
        self.assert_contained(url, "/ratings/historical/united%20states/2011-01-01/")


class TestNormalValuesAreUnchanged(URLEncodingTestCase):
    """Ordinary input must build exactly the same URL as before the change."""

    def test_financials_category(self):
        self.assertEqual(
            self.url_for("financials", lambda: te.getFinancialsDataByCategory(category="assets")),
            "/financials/category/assets")

    def test_financials_category_list_now_works(self):
        # Documented, but used to produce "/financials/category/['assets', 'debt']".
        self.assertEqual(
            self.url_for("financials", lambda: te.getFinancialsDataByCategory(category=["assets", "debt"])),
            "/financials/category/assets,debt")

    def test_earnings_symbols_keep_colon_and_comma(self):
        self.assertEqual(
            self.url_for("earnings", lambda: te.getEarnings(symbols="msft:us")),
            "/earnings-revenues/symbol/msft:us")
        self.assertEqual(
            self.url_for("earnings", lambda: te.getEarnings(symbols=["msft:us", "aapl:us"])),
            "/earnings-revenues/symbol/msft:us,aapl:us")

    def test_earnings_index_keeps_colon(self):
        self.assertEqual(
            self.url_for("earnings", lambda: te.getEarnings(index="ndx:ind")),
            "/earnings-revenues/index/ndx:ind")

    def test_historical_ratings_dates(self):
        self.assertEqual(
            self.url_for("historical", lambda: te.getHistoricalRatings(
                country="United States", initDate="2011-01-01", endDate="2012-01-01")),
            "/ratings/historical/united%20states/2011-01-01/2012-01-01")

    def test_historical_by_ticker_dates(self):
        self.assertEqual(
            self.url_for("historical", lambda: te.getHistoricalByTicker(
                ticker="USURTOT", start_date="2015-03-01", end_date="2015-09-30")),
            "/historical/ticker/USURTOT/2015-03-01/2015-09-30")

    def test_historical_by_ticker_without_start_date_is_unchanged(self):
        # The API accepts "/None"; behaviour deliberately left as it was.
        self.assertEqual(
            self.url_for("historical", lambda: te.getHistoricalByTicker(ticker="USURTOT")),
            "/historical/ticker/USURTOT/None")

    def test_indicator_changes_date(self):
        self.assertEqual(
            self.url_for("indicators", lambda: te.getIndicatorChanges(start_date="2024-10-01")),
            "/changes/2024-10-01")

    def test_latest_updates_date(self):
        self.assertEqual(
            self.url_for("indicators", lambda: te.getLatestUpdates(init_date="2021-06-01")),
            "/updates/2021-06-01")


class TestDatesWithTimesNowWork(URLEncodingTestCase):
    """A validated date may contain a time ("2024-10-18 15:20"). The space used
    to go into the URL unencoded, and Python refused to send the request."""

    def test_latest_updates_with_time(self):
        self.assertEqual(
            self.url_for("indicators", lambda: te.getLatestUpdates(init_date="2024-10-18 15:20")),
            "/updates/2024-10-18%2015:20")

    def test_historical_by_ticker_with_time(self):
        self.assertEqual(
            self.url_for("historical", lambda: te.getHistoricalByTicker(
                ticker="USURTOT", start_date="2015-03-01 10:00")),
            "/historical/ticker/USURTOT/2015-03-01%2010:00")


if __name__ == "__main__":
    unittest.main()
