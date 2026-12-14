
# Trading Economics - Python

[![PyPI version](https://img.shields.io/pypi/v/tradingeconomics.svg)](https://pypi.org/project/tradingeconomics/) ![Unit Tests](https://github.com/tradingeconomics/tradingeconomics-python/actions/workflows/tests.yml/badge.svg) 

The Trading Economics Application Python package provides direct access to millions of time series with economic data, financial markets quotes, commodity prices, crypto currencies data and much more. It also allows you to query Trading Economics  real-time economic calendar and to subscribe to updates. 

#

## Installation


```bash
pip install tradingeconomics
```

Install the latest version directly from GitHub 

```bash
git clone https://github.com/tradingeconomics/tradingeconomics-python.git
cd tradingeconomics-python
python setup.py install
```

#

## Authentication

Protect your credentials! Please set your keys as environment variables before you launch your application. This lets you share your code without disclosing your credentials.

### Windows

In Windows, you can permanently set environment variables using a settings window - just type "environment variables" on windows search to locate it. As an alternative, you can temporarily set them using the command line terminal.

```bash
# windows command line
set apikey=''
```
### Linux / Mac

```bash
export apikey=''
```
### Login - the secure way

```python
import tradingeconomics as te
te.login()
```

### Login - the easy way

```python
import tradingeconomics as te
te.login('')
```
Please subscribe to a plan at https://tradingeconomics.com/api/pricing.aspx to get an API key.

#

## Sample Usage

```python
te.getCalendarData()
te.getIndicatorData(country=['mexico', 'sweden'], output_type='df')
te.getMarketsData(marketsField = 'commodities')
te.getMarketsBySymbol(symbols='aapl:us')
te.getFinancialsData(symbol = 'aapl:us', output_type = 'df')
```

## More examples

https://github.com/tradingeconomics/tradingeconomics-python/tree/main/examples

#

## Docker

Try our python interface in a container without installing anything

```bash
docker run -it --name te-python tradingeconomics-python:latest
```
#

## SSL certificate errors

The package always verifies the TLS certificate of the Trading Economics API, because every request carries your API key. If you see `TLS certificate verification failed` or `CERTIFICATE_VERIFY_FAILED`, your Python installation cannot verify the certificate. Fix the trust store; do not disable verification.

- **macOS, Python from python.org:** run `Install Certificates.command` in your `/Applications/Python 3.x/` folder.
- **Linux containers:** install your distribution's CA package, for example `apt-get install ca-certificates`.
- **Company network that inspects HTTPS traffic:** your company's root certificate must be trusted by Python. Either:
  - use your operating system's trust store (Python 3.10+):
    ```python
    import truststore  # pip install truststore
    truststore.inject_into_ssl()

    import tradingeconomics as te
    ```
  - or set `SSL_CERT_FILE` (and `WEBSOCKET_CLIENT_CA_BUNDLE` for streaming) to a PEM file that contains the public CA certificates plus your company's root certificate. Ask your IT team for the root certificate.
- **Python 3.13 or later, error mentions `Basic Constraints of CA cert not marked critical` or `Missing Authority Key Identifier`:** Python 3.13 applies stricter certificate checks, and some company root certificates do not meet them even when trusted. Use `truststore` as shown above, or ask your IT team to reissue the root certificate.
#

## Documentation

https://docs.tradingeconomics.com

#

## Releasing

When you release, add a section for the new version (the version in `setup.py`) to [CHANGELOG.md](CHANGELOG.md). The release workflow refuses to publish a version that has no section in that file.


#


**Learn More abour our API**

https://tradingeconomics.com/api/

