"""새 provider 의 응답 해석 (외부 호출 없이 모의 응답으로)."""

from datetime import date

import httpx
import pytest

from laughtale.core.config import get_settings
from laughtale.data.base import DataProviderError
from laughtale.data.providers import coinbase, datagokr, ecos, fedboard

H15 = '''"Series Description","2-year","10-year"
"Unit:","Percent:_Per_Year","Percent:_Per_Year"
"Unique Identifier: ","H15/H15/RIFLGFCY02_N.B","H15/H15/RIFLGFCY10_N.B"
"Time Period","RIFLGFCY02_N.B","RIFLGFCY10_N.B"
2026-12-14,4.72,4.86
2026-12-15,ND,4.84
2026-12-16,4.71,4.90
'''


REAL_CLIENT = httpx.Client


def _client(module, monkeypatch, handler):
    monkeypatch.setattr(module.httpx, "Client", lambda **kw: REAL_CLIENT(transport=httpx.MockTransport(handler), **kw))


def test_fedboard_parse_skips_no_data():
    bars = fedboard.parse(H15, "RIFLGFCY02_N.B")
    assert [(b.date.day, b.close) for b in bars] == [(14, 4.72), (16, 4.71)]
    with pytest.raises(DataProviderError):
        fedboard.parse("bad", "RIFLGFCY02_N.B")


def test_ecos_pages_and_values(monkeypatch):
    monkeypatch.setattr(get_settings(), "ecos_api_key", "k")
    monkeypatch.setattr(ecos, "PAGE", 2)
    rows = [{"TIME": f"202612{d:02d}", "DATA_VALUE": v} for d, v in ((10, "1320"), (11, "1319.6"), (14, "1331.5"))]

    def handler(req):
        a, b = map(int, req.url.path.split("/")[6:8])
        return httpx.Response(200, json={"StatisticSearch": {"list_total_count": 3, "row": rows[a - 1:b]}})

    _client(ecos, monkeypatch, handler)
    bars = ecos.EcosProvider().daily_bars("731Y001/0000001", date(2026, 12, 10), date(2026, 12, 14))
    assert [b.close for b in bars] == [1320, 1319.6, 1331.5]
    _client(ecos, monkeypatch, lambda req: httpx.Response(200, json={"RESULT": {"CODE": "INFO-200", "MESSAGE": "없음"}}))
    assert ecos.EcosProvider().daily_bars("731Y001/0000001", date(2026, 12, 10), date(2026, 12, 14)) == []


def test_ecos_needs_key(monkeypatch):
    monkeypatch.setattr(get_settings(), "ecos_api_key", None)
    assert not ecos.EcosProvider().is_available()


def test_datagokr_gold(monkeypatch):
    monkeypatch.setattr(get_settings(), "data_go_kr_key", "k")
    items = [{"basDt": "20261216", "srtnCd": "04020000", "itmsNm": "금 99.99_1Kg", "clpr": "142,500", "mkp": "141000", "hipr": "143000", "lopr": "140500", "trqu": "1000"},
             {"basDt": "20261216", "srtnCd": "04020100", "itmsNm": "미니금 99.99_100g", "clpr": "143000"}]

    def handler(req):
        assert req.url.params["endBasDt"] == "20261217"  # '보다 작은' 조건이라 하루 늘림
        return httpx.Response(200, json={"response": {"body": {"totalCount": 2, "items": {"item": items}}}})

    _client(datagokr, monkeypatch, handler)
    bars = datagokr.DataGoKrProvider().daily_bars(datagokr.GOLD, date(2026, 12, 16), date(2026, 12, 16))
    assert len(bars) == 1 and bars[0].close == 142500


def test_coinbase_utc_day(monkeypatch):
    def handler(req):
        return httpx.Response(200, json=[[1797292800, 1, 3, 2, 2.5, 10], [1797206400, 1, 3, 2, 2.0, 10]])  # 2026-12-15, 12-14 UTC

    _client(coinbase, monkeypatch, handler)
    bars = coinbase.CoinbaseProvider().daily_bars("BTC-USD", date(2026, 12, 14), date(2026, 12, 15))
    assert [(b.date, b.close) for b in bars] == [(date(2026, 12, 14), 2.0), (date(2026, 12, 15), 2.5)]
