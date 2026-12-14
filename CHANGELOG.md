# Changelog

All notable changes to the `tradingeconomics` PyPI package. Newest first.

When you release, add a section here for the new version (the version in
`setup.py`). The release workflow refuses to publish a version that has no
section in this file.

## 4.6.0 - 2026-12-14

### Security
- The API key is only sent over `https://` and `wss://`. Plain `http://` and `ws://` are refused, except to localhost. Hosts outside tradingeconomics.com trigger a warning.
- `getMarketsIntradayByInterval()` sends the key only in the `Authorization` header, no longer in the URL.
- Decompressed API responses are limited to 256 MB (`functions.MAX_RESPONSE_BYTES`).
- `login()` no longer shows any part of the API key. It returns `"Logged in"`.

### Fixed
- The stream now reconnects after a dropped connection (in a loop, not by recursion), and Ctrl+C stops it.
- Values placed in the URL path (financials category, earnings symbols, dates) are URL-encoded. Dates that include a time now work.

### Changed
- `requirements.txt` matches `install_requires` in `setup.py`. The unused `requests` pin is removed.
- The Dockerfile builds from this repository, runs as a non-root user and pins its base image.

### Removed
- `functions.makeRequestAndParse()`, which was unused.

## 4.5.12 - 2026-12-04

### Security
- TLS certificates are always verified, for both HTTPS and the stream. `functions.setup_ssl_context()` is deprecated and does nothing.

## 4.5.11 - 2026-07-08
### Added
- `country` argument to `getMarketsData()`.

## 4.5.10 - 2026-05-12
- No release notes recorded.

## 4.5.9 - 2026-02-17
### Added
- `getMarketsDiscontinued()`.

## 4.5.8 - 2026-01-29
### Fixed
- Comtrade requests.

## 4.5.7 - 2025-12-15
- No release notes recorded.

## 4.5.5 - 2025-10-13
### Added
- `end_date` argument to `getHistoricalByTicker()`.

## 4.5.4 - 2025-09-03
### Added
- `country` and `date` arguments to indicators `getHistoricalLatest()`.

## 4.5.3 - 2025-08-27
### Fixed
- `type` parameter of `getMarketsData()` is optional.

## 4.5.2 - 2025-08-26
### Added
- `type` parameter to `getMarketsData()`, for bonds only.

## 4.4.1 - 2024-11-28
### Added
- `getForecastsUpdates()`.

## 4.4.0 - 2024-11-01
### Added
- `getIndicatorChanges()`.

## 4.3.12 - 2024-10-17
### Fixed
- `getIndicatorData(country='portugal')` called the wrong endpoint.

## 4.3.10 / 4.3.11 - 2024-09-30
### Added
- `calendar` argument to `getIndicatorData()`.

## 4.3.9
### Fixed
- Methods return errors so applications can catch them.

## 4.3.8
### Added
- `event` argument to `getCalendarData()`.

## 4.3.5
### Added
- `getCalendarEvents()`.

## 4.3.4 - 2023-12-14
### Added
- `getIpo()` and `getStockSplits()`.

## 4.3.3 - 2023-10-23
### Added
- `getCreditRatings()` and `getHistoricalCreditRatings()`.

## 4.3.2 - 2023-10-18
### Added
- `getDividends()`.

## 4.3.1 - 2023-09-21
### Fixed
- Methods that take a date also accept a datetime.

## 4.3.0 - 2023-08-11
### Added
- `getCmtLastUpdates()`.

## 4.2.9 - 2023-07-19
### Added
- Markets symbology by country.

## 4.2.8 - 2023-07-11
### Added
- `values` parameter to `getCalendar()`.

## 4.2.7 - 2023-07-04
### Changed
- Repository moved to `tradingeconomics/tradingeconomics-python`.

## 4.2.4 - 2023-06-28
### Added
- `getSectors()`, and `sector` and `index` arguments to `getEarnings()`.

## 4.2.3 - 2023-04-20
### Changed
- `getEarnings()` uses the earnings-revenues endpoint.

## 4.2.2 - 2023-03-27
### Fixed
- `getFinancialsDataCategory()` used a dictionary before creating it.

## 4.2.1 - 2023-03-22
### Fixed
- `getIndicatorData()` for `/country/all/{indicator}`.

## 4.1 - 2023-02-07
### Added
- `getFinancialsHistorical()` and `getCalendarEventsByGroup()`.

## 3.9 - 2023-01-27
### Changed
- How the client key is shown after login.

## 3.8 - 2023-01-26
### Added
- API key from environment variables.

## 3.6 - 2022-12-13
### Added
- `getFinancialsDataByCategory()` and `getFinancialsCategoryList()`.

## 0.3.5 - 2022-10-27
### Changed
- `getMarketsIntradayByInterval()` raises an error when the interval is missing, or when the start and end dates are the same.

## 0.3.4 - 2022-10-26
### Added
- `getMarketsIntradayByInterval()` defaults to a 1-minute interval.

## 0.3.3 - 2022-09-29
### Fixed
- Stream accepts topics in upper case, e.g. `'COMMODITIES'`.

## 0.3.2 - 2022-09-29
### Fixed
- Stream symbols such as `'EURUSD:CUR'` are upper-cased and topics such as `'commodities'` lower-cased, whether given as a string, a comma-separated string or a list.

## 0.3.1 - 2022-09-20
### Security
- Removed a print that showed the API key on every request.

## 0.2.999 - 2022-09-15
### Added
- `getCmtSnapshotByType()`, `getCmtTotalByTypeAndMainCategory()` and `getStocksByCountry()`.

## 0.2.998 - 2022-08-24
### Fixed
- The request function no longer converts the response to a dict (the API already returns a list of dicts).
- `getHistoricalFinancials()` requires `category` and `symbol`.

## 0.2.997 - 2022-08-24
### Added
- `dataRequest()`, the shared request function used by all methods.

## 0.2.996 - 2022-08-19
### Added
- `getAllCountries()`.

## 0.2.994 - 2022-07-12
### Changed
- New columns in `getMarketData()`.

## 0.2.993 - 2022-05-23
### Added
- `getHistoricalUpdates()`.

## 0.2.992 - 2022-05-19
### Added
- `getCalendarUpdates()`.

## 0.2.991 - 2022-05-11
### Added
- `getMarketsSymbology()`.

## 0.2.990 - 2022-03-31
### Changed
- Markets crypto endpoint.

## 0.2.989 - 2022-03-10
### Changed
- Stream accepts symbols and symbol lists in lower or upper case.

## 0.2.988 - 2021-11-14
### Fixed
- `getTotalByType` renamed to `getCmtTotalByType` in `__init__.py`.

## 0.2.987 - 2021-11-12
### Added
- `marketStockDescriptions()`.

## 0.2.986 - 2021-10-28
### Added
- `getPeers()`, and a `time` parameter to `getLatestUpdates()`.

## 0.2.985 - 2021-09-21
### Added
- `search.py`.

## 0.2.982 - 0.2.984 - 2021-08-24 to 2021-09-17
### Added
- `getDiscontinuedIndicator()`.
### Changed
- `getFinancialsData()` and `getNews()`.

## 0.2.980 - 2021-07-06
### Added
- Comtrade `getCmtCountryByCategory()`, `getTotalByType()` and `getCmtCountryFilterByType()`.

## 0.2.978 / 0.2.979 - 2021-06-21
### Added
- `financials.py` and `historicalFinancials.py`.
### Fixed
- Dashes between categories in financials.

## 0.2.977 - 2021-02-18
### Added
- `getCurrencyCross()`.

## 0.2.976 - 2021-01-22
### Added
- `historicalEurostat.py`.

## 0.2.975 - 2021-01-21
### Added
- `eurostat.py`.

## 0.2.974 - 2020-10-28
### Fixed
- SSL verification enabled for the stream.
