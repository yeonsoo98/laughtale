"""관심 종목 표: PER, 적정주가 계산, 붙여넣기 파싱, 묶음 API (네트워크 없이)."""

from laughtale.api.routers.watch import _query, parse_paste
from laughtale.modules.watch.board import valuation

from .test_portfolio_api import login

DATA = {"yahoo": "AAPL", "market_cap": 1e12,
        "quarters": [{"quarter": f"2026-0{m}-30", "actual": a, "estimate": None, "surprise": None, "method": "normalized"}
                     for m, a in ((3, 2.0), (6, 2.5), (7, 2.5), (9, 3.0))],
        "estimate": {"0y": {"avg": 11.0, "n": 30}, "+1y": {"avg": 12.0, "n": 28}}}


def test_valuation_steps():
    v = valuation(200.0, DATA, None)
    assert v["eps_ttm"] == 10.0 and v["per"] == 20.0 and v["base_per"] == 20.0
    assert v["eps_fwd"] == 12.0 and v["fair"] == 240.0 and abs(v["upside"] - 20.0) < 1e-9
    assert v["calc"]["analysts"] == 28 and v["calc"]["eps_fwd_label"] == "내년"


def test_valuation_basis_and_target():
    assert valuation(200.0, DATA, None, "0y")["fair"] == 220.0
    assert valuation(200.0, DATA, None, "ttm")["fair"] == 200.0  # 지금 PER x 지금 EPS = 현재가
    v = valuation(200.0, DATA, 15.0)
    assert v["fair"] == 180.0 and v["calc"]["base_is_user"]


def test_valuation_loss_and_missing():
    loss = {**DATA, "quarters": [{**q, "actual": -1.0} for q in DATA["quarters"]]}
    v = valuation(50.0, loss, None)
    assert v["per"] is None and v["fair"] is None and "적자" in v["calc"]["issue"]
    v = valuation(50.0, {**DATA, "quarters": DATA["quarters"][:2]}, None)
    assert v["eps_ttm"] is None and "4개 미만" in v["calc"]["issue"]
    assert valuation(50.0, None, None)["fair"] is None


def test_parse_paste():
    rows = parse_paste("m7\n테슬라\n애플\n\n관심\n- 블록\nCEG(SMR)\n\n\n국내 주식\n삼성전자\n")
    assert rows == [("m7", "테슬라"), ("m7", "애플"), ("관심", "블록"), ("관심", "CEG(SMR)"), ("국내 주식", "삼성전자")]
    assert _query("CEG(SMR)") == "CEG" and _query("Nuscale Power Corp") == "Nuscale Power"


def test_groups_items_and_import(client, monkeypatch):
    from laughtale.data import registry
    from laughtale.modules.watch import board as board_mod

    for p in registry.list_providers():
        monkeypatch.setattr(p, "search", lambda q: [])
    monkeypatch.setattr(board_mod, "_prices_parallel", lambda items, today: {})
    monkeypatch.setattr(board_mod.earnings, "fetch", lambda p, s: {"yahoo": s, "market_cap": None, "quarters": [], "estimate": {}})
    login(client, "watch_user")
    prev = client.post("/api/watch/import/preview", json={"text": "M7\n엔비디아\n\n국내\n삼성 전자\n어디에도없는회사"}).json()["rows"]
    assert prev[0]["candidates"][0]["symbol"] == "NVDA" and prev[1]["candidates"][0]["symbol"] == "005930"
    assert prev[2]["candidates"] == []
    items = [{"group": r["group"], "line": r["line"], **({k: r["candidates"][0][k] for k in ("provider", "symbol", "name", "asset_class", "currency")} if r["candidates"] else {})}
             for r in prev]
    assert client.post("/api/watch/import", json={"items": items}).json() == {"added": 3, "skipped": 0}
    assert client.post("/api/watch/import", json={"items": items}).json() == {"added": 0, "skipped": 3}
    assert client.get("/api/watch/groups").json() == [{"name": "M7", "count": 1}, {"name": "국내", "count": 2}]
    b = client.get("/api/watch/board", params={"group": "국내"}).json()
    assert [r["name"] for r in b["rows"]] == ["삼성전자", "어디에도없는회사"] and b["rows"][1]["note"].startswith("비상장")
    rid = b["rows"][0]["id"]
    assert client.patch(f"/api/watch/items/{rid}", json={"target_per": 12, "memo": "메모"}).status_code == 200
    r0 = client.get("/api/watch/board", params={"group": "국내"}).json()["rows"][0]
    assert r0["target_per"] == 12 and r0["memo"] == "메모"
    ids = [r["id"] for r in b["rows"]][::-1]
    client.post("/api/watch/order", json={"ids": ids})
    assert [r["id"] for r in client.get("/api/watch/board", params={"group": "국내"}).json()["rows"]] == ids
    assert client.patch("/api/watch/groups/M7", json={"name": "빅테크"}).status_code == 200
    assert client.delete("/api/watch/groups/국내").status_code == 204
    assert client.get("/api/watch/groups").json() == [{"name": "빅테크", "count": 1}]
    assert client.get("/api/watch/board", params={"basis": "bad"}).status_code == 400


def test_listing_check_and_convert(client, monkeypatch):
    """비상장으로 담은 종목이 상장하면 찾아 주고, 바꾸면 묶음과 메모를 유지."""
    import laughtale.api.routers.watch as W
    from laughtale.core.types import AssetClass, Instrument, Market
    from laughtale.data import registry

    W._listing_cache.clear()
    hits = {"Zeta Rocket": [Instrument(symbol="ZRKT.TO", name="Zeta Rocket Corp", asset_class=AssetClass.EQUITY, market=Market.US, currency="CAD", provider="yahoo"),
                            Instrument(symbol="ZRKT", name="Zeta Rocket Corp", asset_class=AssetClass.EQUITY, market=Market.US, currency="USD", provider="yahoo")]}
    for p in registry.list_providers():
        monkeypatch.setattr(p, "search", lambda q: hits.get(q, []))
    login(client, "listing_user")
    for name in ("Zeta Rocket (비상장)", "Nothing Yet", "앤트로픽 (비상장)"):
        client.post("/api/watch/items", json={"group": "비상장", "provider": "manual", "symbol": f"manual:{name}", "name": name, "asset_class": "other", "currency": "USD", "memo": "메모"})
    found = {x["name"]: x["candidate"]["symbol"] for x in client.get("/api/watch/listing-check").json()}
    assert found == {"Zeta Rocket (비상장)": "ZRKT", "앤트로픽 (비상장)": "ANT"}  # 다른 거래소 (.TO) 제외, 한글은 내장 목록
    aid = next(x["asset_id"] for x in client.get("/api/watch/listing-check").json() if x["candidate"]["symbol"] == "ZRKT")
    r = client.post("/api/watch/convert", json={"asset_id": aid, "provider": "yahoo", "symbol": "ZRKT", "name": "제타 로켓"}).json()
    assert r == {"changed": 1, "removed": 0}
    monkeypatch.setattr("laughtale.modules.watch.board._prices_parallel", lambda items, today: {})
    monkeypatch.setattr("laughtale.modules.watch.board.earnings.fetch", lambda p, s: {"yahoo": s, "market_cap": None, "quarters": [], "estimate": {}})
    rows = client.get("/api/watch/board", params={"group": "비상장"}).json()["rows"]
    z = next(x for x in rows if x["symbol"] == "ZRKT")
    assert z["provider"] == "yahoo" and z["memo"].startswith("메모") and "ZRKT 로 전환" in z["memo"]
