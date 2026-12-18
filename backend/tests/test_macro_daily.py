"""오늘의 거시경제: 손 계산 값으로 확인. 네트워크, LLM 은 쓰지 않음."""

from datetime import date

import pytest

from laughtale.modules.macro import comment as C
from laughtale.modules.macro.daily import BY_KEY, build, indicator, say, upcoming


def test_indicator_pct_hand_values():
    # 1,380 → 1,393.8 : (1393.8 / 1380 - 1) = 0.01 (1.0%), 기준 0.7% 넘어 '크게'
    ind = indicator(BY_KEY["usdkrw"], [(date(2026, 12, 15), 1380.0), (date(2026, 12, 16), 1393.8)], "한국은행 ECOS 매매기준율")
    assert ind["change"] == pytest.approx(0.01)
    assert ind["big"] and ind["source"] == "한국은행 ECOS 매매기준율"
    assert say(ind) == "원/달러 환율 1,394원, 전 거래일보다 1.0% 올라 크게 움직임"


def test_indicator_pp_hand_values():
    # 4.71 → 4.66 : -0.05%p, 기준 0.08%p 미만이라 크지 않음
    ind = indicator(BY_KEY["ust2y"], [(date(2026, 12, 15), 4.71), (date(2026, 12, 16), 4.66)])
    assert ind["change"] == pytest.approx(-0.05)
    assert not ind["big"]
    assert say(ind) == "미국 국채 2년 4.66%, 전 거래일보다 0.05%p 내려"


def test_indicator_needs_two_points_and_skips_none():
    assert indicator(BY_KEY["ndx"], [(date(2026, 12, 16), 21000.0)]) is None
    ind = indicator(BY_KEY["ndx"], [(date(2026, 12, 12), 20000.0), (date(2026, 12, 15), None), (date(2026, 12, 16), 20400.0)])
    assert ind["prev_date"] == "2026-12-12" and ind["change"] == pytest.approx(0.02) and ind["big"]


def test_upcoming_schedule_and_todo():
    up = upcoming(date(2026, 12, 18), days=45)
    fomc = [u for u in up if u["name"] == "미국 FOMC 금리 결정"]
    assert [u["date"] for u in fomc] == ["2027-01-27"] and fomc[0]["verified"]
    # 2026년 9월 이후 금통위 날짜는 아직 확인 못 함 → 확인 중으로 나옴
    assert any(u["date"] is None and not u["verified"] and "한국은행" in u["name"] for u in up)
    assert upcoming(date(2026, 3, 1), days=20)[0]["date"] == "2026-03-18"


def test_build_lines_concepts():
    a = indicator(BY_KEY["usdkrw"], [(date(2026, 12, 15), 1380.0), (date(2026, 12, 16), 1393.8)])
    b = indicator(BY_KEY["ust2y"], [(date(2026, 12, 15), 4.71), (date(2026, 12, 16), 4.66)])
    card = build([a, b], [{"title": "t", "link": "https://x", "source": "연준 보도자료", "date": ""}], date(2026, 12, 18))
    assert card["big"] == ["usdkrw"] and card["concepts"] == ["fx-effect"]
    assert len(card["lines"]) == 1 and card["headlines"][0]["title"] == "t"


def test_comment_hidden_without_key_and_numbers_only(monkeypatch):
    a = indicator(BY_KEY["usdkrw"], [(date(2026, 12, 15), 1380.0), (date(2026, 12, 16), 1393.8)])
    card = build([a], [{"title": "기사 제목", "link": "https://x", "source": "s", "date": ""}], date(2026, 12, 18))
    assert C.comment(card, None) is None and C.comment(card, "") is None
    sent = C.numbers_only(card)
    assert set(sent[0]) == {"name", "value", "unit", "change", "change_kind", "big"}
    assert "기사 제목" not in str(sent)

    class Block:
        type = "text"
        text = "원/달러 환율 1% 상승 — 크게 움직임"

    class Res:
        stop_reason = "end_turn"
        content = (Block(),)

    seen = {}

    class Msgs:
        def create(self, **kw):
            seen.update(kw)
            return Res()

    class Fake:
        def __init__(self, **kw):
            self.beta = type("B", (), {"messages": Msgs()})()

    monkeypatch.setattr(C.anthropic, "Anthropic", Fake)
    out = C.comment(card, "k")
    assert out == "원/달러 환율 1% 상승 ,  크게 움직임"  # 긴 대시는 쉼표로 바꿈
    assert "—" not in out and seen["model"] == "claude-opus-5-5" and "기사 제목" not in str(seen["messages"])
    Res.stop_reason = "refusal"
    assert C.comment(card, "k") is None


def test_parse_rss_titles_links_only():
    from laughtale.data.news import parse_rss
    xml = """<rss><channel><title>feed</title>
    <item><title> A  release </title><link>https://www.federalreserve.gov/a.htm</link><description>본문</description></item>
    <item><title>B</title><link>http://insecure</link></item>
    <item><title>C</title><link>https://www.federalreserve.gov/c.htm</link></item></channel></rss>"""
    out = parse_rss(xml, "연준 보도자료", limit=5)
    assert [o["title"] for o in out] == ["A release", "C"]
    assert all("본문" not in str(o) for o in out)


def test_macro_today_api_stores_one_card(client, monkeypatch):
    import laughtale.modules.macro.service as S
    calls = []
    a = indicator(BY_KEY["ust2y"], [(date(2026, 12, 15), 4.71), (date(2026, 12, 16), 4.66)])
    monkeypatch.setattr(S, "collect", lambda db, today: calls.append(1) or [a])
    monkeypatch.setattr(S, "headlines", list)
    r = client.get("/api/public/macro/today").json()
    assert r["indicators"][0]["key"] == "ust2y" and r["comment"] is None and r["comment_model"] is None
    client.get("/api/public/macro/today")
    assert len(calls) == 1  # 하루 한 장, 두 번째는 저장된 카드
