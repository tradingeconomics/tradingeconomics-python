import json
import urllib
import pandas as pd
import sys
from . import glob
import ssl
from . import functions as fn
from dateutil.relativedelta import relativedelta
from typing import List, Union, Optional

PY3 = sys.version_info[0] == 3

if PY3:  # Python 3+
    from urllib.request import urlopen  # type: ignore
    from urllib.parse import quote  # type: ignore
else:  # Python 2.X
    from urllib import urlopen  # type: ignore
    from urllib import quote  # type: ignore


class ParametersError(ValueError):
    pass


class CredentialsError(ValueError):
    pass


class LoginError(AttributeError):
    pass


class DateError(ValueError):
    pass


class WebRequestError(ValueError):
    pass


def getEarnings(
    symbols: Optional[Union[str, List[str]]] = None,
    country: Optional[Union[str, List[str]]] = None,
    index: Optional[Union[str, List[str]]] = None,
    sector: Optional[Union[str, List[str]]] = None,
    initDate: Optional[str] = None,
    endDate: Optional[str] = None,
    output_type: Optional[str] = None,
):
    """
    Returns earnings and revenues calendar data.
    ==========================================================

    Parameters:
    -----------
    symbols: string or list of strings, optional
            Get earnings and revenues for the symbol/s specified.

    country: string or list of strings, optional
            Get earnings and revenues from stocks of specific countries.

    index: string or list of strings, optional
            Get earnings and revenues of stocks belonging to a specific indexes.

    sector: string or list, optional
            Get earnings and revenues of stocks belonging to a specific sectors.

    initDate: string with format: YYYY-MM-DD.
            For example: '2022-01-01'

    endDate: string with format: YYYY-MM-DD.
            For example: '2023-01-01'

    output_type: string.
            'dict'(default) for dictionary format output, 'df' for data frame,
            'raw' for list of dictionaries directly from the web.

    Example
    -------
    getEarnings(symbols = 'msft:us', initDate='2016-01-01', endDate='2017-12-31')
    getEarnings(country = 'united states')
    """

    linkAPI = "/earnings-revenues"
    # stringOrList keeps ":" and "," literal (the API expects "msft:us") and
    # encodes everything else, so a symbol cannot change the URL path.
    if symbols:
        linkAPI += "/symbol/" + fn.stringOrList(symbols)

    elif country and fn.stringOrList(country):
        linkAPI += "/country/" + fn.stringOrList(country)

    elif index:
        # 'ndx:ind' stays literal: stringOrList keeps ":" and ","
        linkAPI += "/index/" + fn.stringOrList(index)

    elif sector and fn.stringOrList(sector):
        linkAPI += "/sector/" + fn.stringOrList(sector)

    linkAPI = fn.checkDates(linkAPI, initDate, endDate)

    return fn.dataRequest(api_request=linkAPI, output_type=output_type)


def getEarningsType(type=None, output_type=None):

    linkAPI = "/earnings?type="
    if type:
        linkAPI += quote((type), safe="")

    return fn.dataRequest(api_request=linkAPI, output_type=output_type)
