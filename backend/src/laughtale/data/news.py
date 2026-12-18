"""헤드라인: 제목과 링크만 (기사 본문은 가져오지 않음, 저작권).

- 연준 보도자료 RSS: 공공 저작물 (federalreserve.gov/disclaimer.htm)
- 정책브리핑(korea.kr) 등 국내 공공 RSS 는 주소 확인 후 추가 (TODO). 연합뉴스 RSS 는 상업 이용 금지라 쓰지 않음
"""

import logging
import re
from xml.etree import ElementTree

import httpx

log = logging.getLogger(__name__)
FEEDS = [("연준 보도자료", "https://www.federalreserve.gov/feeds/press_all.xml")]


def parse_rss(text: str, source: str, limit: int = 3) -> list[dict]:
    root = ElementTree.fromstring(text)
    out = []
    for item in root.iter("item"):
        title, link = (item.findtext("title") or "").strip(), (item.findtext("link") or "").strip()
        if title and link.startswith("https://"):
            out.append({"title": re.sub(r"\s+", " ", title), "link": link, "source": source, "date": (item.findtext("pubDate") or "").strip()})
        if len(out) >= limit:
            break
    return out


def headlines(limit: int = 3) -> list[dict]:
    out = []
    for source, url in FEEDS:
        try:
            r = httpx.get(url, timeout=20, headers={"User-Agent": "laughtale"}, follow_redirects=True)
            r.raise_for_status()
            out += parse_rss(r.text, source, limit)
        except (httpx.HTTPError, ElementTree.ParseError) as e:
            log.warning("헤드라인 %s 실패: %s", source, e)
    return out
