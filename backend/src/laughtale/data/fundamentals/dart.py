"""금감원 OpenDART → 국내 상장사 연간 재무 (연결 우선, 없으면 별도). 무료 키 필요 (LT_DART_API_KEY).

- 회사 고유번호: corpCode.xml (zip) 을 받아 종목코드 → 고유번호 (var/dart_corp.json 에 보관)
- 재무: fnlttSinglAcntAll (사업보고서 11011). 한 번에 당기, 전기, 전전기 3년치
- 주식 수: stockTotqySttus (보통주 유통 주식 수)
아직 실제 키로 확인하지 않음 (회사 노트북에 개인 키를 두지 않음). 데스크탑에서 키 넣고 network 테스트로 확인
"""

import io
import json
import xml.etree.ElementTree as ET
import zipfile
from datetime import date

import httpx

from laughtale.core.config import ROOT, get_settings
from laughtale.data.fundamentals.base import Fundamentals, FundamentalsError, merge_years

BASE = "https://opendart.fss.or.kr/api"
CORP_CACHE = ROOT / "var" / "dart_corp.json"

# 표준 항목 → IFRS account_id 후보 (앞이 우선)
ACCOUNTS = {
    "revenue": ["ifrs-full_Revenue", "ifrs_Revenue"],
    "operating_income": ["dart_OperatingIncomeLoss"],
    "net_income": ["ifrs-full_ProfitLossAttributableToOwnersOfParent", "ifrs-full_ProfitLoss"],
    "ocf": ["ifrs-full_CashFlowsFromUsedInOperatingActivities"],
    "capex": ["ifrs-full_PurchaseOfPropertyPlantAndEquipment"],
    "da": ["ifrs-full_DepreciationAndAmortisationExpense", "ifrs-full_AdjustmentsForDepreciationAndAmortisationExpense"],
    "dividends_paid": ["ifrs-full_DividendsPaidClassifiedAsFinancingActivities"],
    "equity": ["ifrs-full_EquityAttributableToOwnersOfParent", "ifrs-full_Equity"],
    "cash": ["ifrs-full_CashAndCashEquivalents"],
}
DEBT = ["ifrs-full_ShortTermBorrowings", "ifrs-full_CurrentPortionOfLongtermBorrowings", "ifrs-full_LongtermBorrowings",
        "dart_BondsIssued", "ifrs-full_BondsIssued", "dart_ShortTermBorrowings", "dart_LongTermBorrowingsGross"]
POSITIVE = {"capex", "dividends_paid"}


def _key() -> str:
    k = get_settings().dart_api_key
    if not k:
        raise FundamentalsError("DART 키 없음 (LT_DART_API_KEY). Yahoo 재무로 대체")
    return k


def corp_codes(client: httpx.Client) -> dict[str, tuple[str, str]]:
    """종목코드 → (고유번호, 회사명). 파일 캐시."""
    if CORP_CACHE.exists():
        return {k: tuple(v) for k, v in json.loads(CORP_CACHE.read_text(encoding="utf-8")).items()}
    r = client.get(f"{BASE}/corpCode.xml", params={"crtfc_key": _key()})
    r.raise_for_status()
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        root = ET.fromstring(z.read(z.namelist()[0]))
    out = {}
    for el in root.iter("list"):
        stock = (el.findtext("stock_code") or "").strip()
        if stock:
            out[stock] = (el.findtext("corp_code").strip(), el.findtext("corp_name").strip())
    CORP_CACHE.parent.mkdir(parents=True, exist_ok=True)
    CORP_CACHE.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    return out


def _amount(s: str | None) -> float | None:
    if s is None:
        return None
    s = s.replace(",", "").strip()
    if not s or s == "-":
        return None
    try:
        return float(s)
    except ValueError:
        return None


def parse_statement(items: list[dict], bsns_year: int) -> dict[int, dict]:
    """fnlttSinglAcntAll 응답 list → {연도: 값}. 당기(thstrm), 전기(frmtrm), 전전기(bfefrmtrm)."""
    by_id: dict[str, list[dict]] = {}
    for it in items:
        by_id.setdefault(it.get("account_id", ""), []).append(it)
    out: dict[int, dict] = {bsns_year - i: {} for i in range(3)}
    cols = [("thstrm_amount", 0), ("frmtrm_amount", 1), ("bfefrmtrm_amount", 2)]

    def pick(ids: list[str], col: str) -> float | None:
        for i in ids:
            for it in by_id.get(i, []):
                v = _amount(it.get(col))
                if v is not None:
                    return v
        return None

    for col, back in cols:
        y = bsns_year - back
        for field, ids in ACCOUNTS.items():
            v = pick(ids, col)
            if v is not None:
                out[y][field] = abs(v) if field in POSITIVE else v
        debt = [pick([i], col) for i in DEBT]
        if any(v is not None for v in debt):
            out[y]["total_debt"] = sum(v or 0.0 for v in debt)
    return out


class DartProvider:
    name = "dart"

    def available(self) -> bool:
        return bool(get_settings().dart_api_key)

    def annual(self, symbol: str, years: int = 9) -> Fundamentals:
        key = _key()
        with httpx.Client(timeout=30) as c:
            codes = corp_codes(c)
            if symbol not in codes:
                raise FundamentalsError(f"DART 에 없는 종목코드: {symbol}")
            corp, name = codes[symbol]
            last = date.today().year - 1
            merged: dict[int, dict] = {}
            for by in range(last, last - years, -3):
                for fs in ("CFS", "OFS"):  # 연결 우선
                    r = c.get(f"{BASE}/fnlttSinglAcntAll.json",
                              params={"crtfc_key": key, "corp_code": corp, "bsns_year": by, "reprt_code": "11011", "fs_div": fs})
                    d = r.json()
                    if d.get("status") == "000":
                        for y, vals in parse_statement(d["list"], by).items():
                            merged.setdefault(y, vals)
                        break
            shares = None
            r = c.get(f"{BASE}/stockTotqySttus.json", params={"crtfc_key": key, "corp_code": corp, "bsns_year": last, "reprt_code": "11011"})
            d = r.json()
            if d.get("status") == "000":
                for it in d["list"]:
                    if "보통" in it.get("se", ""):
                        shares = _amount(it.get("distb_stock_co"))
        if not merged:
            raise FundamentalsError(f"{symbol}: DART 재무 없음 (최근 사업보고서 미제출?)")
        rows = {date(y, 12, 31): {**v, "shares": shares if y == last else None} for y, v in merged.items()}
        return Fundamentals(source="dart", symbol=symbol, name=name, currency="KRW", years=merge_years(rows, 3), shares_now=shares,
                            notes=["금감원 OpenDART 사업보고서 (연결 우선)", "12월 결산 가정"])
