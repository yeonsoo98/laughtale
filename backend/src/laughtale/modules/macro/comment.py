"""AI 한 줄 코멘트 (Claude API). 숫자 데이터만 넣고, 키가 없으면 만들지 않음 (화면에서 칸을 숨김).

기사 본문, 사용자 정보는 넣지 않음. 매수, 매도 권유와 예측은 하지 않도록 지시. 화면에는 'AI 가 쓴 문장'으로 표시.
"""

import json
import logging

import anthropic

log = logging.getLogger(__name__)
MODEL = "claude-opus-5-5"
SYSTEM = (
    "너는 투자가 처음인 한국 사회초년생에게 오늘의 거시경제 숫자를 한 문장으로 풀어 주는 도우미다. "
    "주어진 숫자만 근거로 쓴다. 숫자에 없는 사실, 원인 추측, 앞으로의 전망, 사거나 팔라는 말은 쓰지 않는다. "
    "60자 안팎의 한국어 한 문장, 개조식 명사형 종결(예: '~ 움직임', '~ 상승'), 가운뎃점과 긴 대시 문자는 쓰지 않는다."
)


def numbers_only(card: dict) -> list[dict]:
    """LLM 에 보낼 값: 지표 이름, 값, 단위, 변화만."""
    return [{"name": i["name"], "value": round(i["value"], 4), "unit": i["unit"], "change": round(i["change"], 5),
             "change_kind": "비율" if i["change_kind"] == "pct" else "%p 차이", "big": i["big"]} for i in card["indicators"]]


def comment(card: dict, api_key: str | None) -> str | None:
    if not api_key or not card.get("indicators"):
        return None
    client = anthropic.Anthropic(api_key=api_key, timeout=60.0)
    try:
        res = client.beta.messages.create(
            model=MODEL,
            max_tokens=2000,
            system=SYSTEM,
            output_config={"effort": "low"},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            messages=[{"role": "user", "content": "오늘 숫자 (JSON):\n" + json.dumps(numbers_only(card), ensure_ascii=False)}],
        )
    except anthropic.APIStatusError as e:
        log.warning("AI 코멘트 실패 (%s): %s", e.status_code, e.message)
        return None
    except anthropic.APIConnectionError as e:
        log.warning("AI 코멘트 연결 실패: %s", e)
        return None
    if res.stop_reason == "refusal":
        return None
    text = " ".join(b.text for b in res.content if b.type == "text").strip()
    return text.replace("·", ", ").replace("—", ", ").replace("–", "~")[:200] or None
