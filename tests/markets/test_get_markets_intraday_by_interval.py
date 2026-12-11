import unittest
from unittest.mock import patch
from tradingeconomics import glob
from tradingeconomics.markets import getMarketsIntradayByInterval


class TestGetMarketsIntradayByInterval(unittest.TestCase):

    def setUp(self):
        self._saved_key = glob.apikey
        glob.apikey = "TESTKEY:TESTSECRET"

    def tearDown(self):
        glob.apikey = self._saved_key

    @patch("tradingeconomics.markets.fn.dataRequest", return_value={"intraday": "ok"})
    def test_url_has_no_api_key(self, mock_request):
        # The key is sent in the Authorization header by dataRequest, never in the URL.
        result = getMarketsIntradayByInterval(
            symbol="CL1:COM",
            interval="1m",
            initDate="2024-01-01",
            endDate="2024-01-02",
        )

        expected_url = "/markets/intraday/CL1:COM?agr=1m&d1=2024-01-01&d2=2024-01-02"
        mock_request.assert_called_once_with(expected_url, None)
        self.assertNotIn("client=", expected_url)
        self.assertEqual(result, {"intraday": "ok"})

    @patch("tradingeconomics.markets.fn.dataRequest", return_value={"intraday": "ok"})
    def test_url_without_dates(self, mock_request):
        getMarketsIntradayByInterval(
            symbol=["CL1:COM", "AAPL:US"], interval="5m", initDate=None, endDate=None
        )

        url = mock_request.call_args[0][0]
        self.assertEqual(url, "/markets/intraday/CL1:COM,AAPL:US?agr=5m")
        self.assertNotIn("TESTSECRET", url)


if __name__ == "__main__":
    unittest.main()
