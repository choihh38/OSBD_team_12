"""가격 추출 + 원화 환산 (통합 버전). app에서는 이 파일만 import한다.

    from price.price import extract_price, convert_to_krw

- import해도 입력창이 뜨지 않는다 (input() 없음).
- extract_price: 통화 기호가 앞(¥1,980, $12.99, €5,50)이나 뒤(1,980円, 12.99 USD)에 와도 읽는다.
- convert_to_krw: Frankfurter 환율 + 1시간 캐시. API가 실패하면 마지막 성공 환율을 쓰고
  결과의 stale=True로 알려 준다 (화면에 그 사실을 표시할 것).
"""
import re
import time
import unicodedata
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

import requests

CURRENCIES = {"JPY": "일본", "CNY": "중국", "USD": "미국", "EUR": "유럽(유로존)"}

# 통화별 (앞에 붙는 기호, 뒤에 붙는 표기). 입력은 NFKC로 정규화하므로 ￥→¥, ＄→$ 는 자동 처리된다.
_SYMBOLS = {
    "JPY": (r"¥", r"円|JPY"),
    "CNY": (r"¥|元|￥", r"元|CNY|RMB"),
    "USD": (r"\$", r"USD"),
    "EUR": (r"€", r"EUR"),
}
_NUM = r"\d[\d.,]*"

CACHE_TTL = 3600  # 환율 캐시 1시간
_rate_cache = {}  # {통화: (조회시각, 환율, 기준일)}


def _parse_number(s):
    """'1,980' '1.980' '5,50' '1.234,50' '12.99' -> Decimal. 실패하면 None."""
    s = s.strip(".,")
    if not s:
        return None
    if "." in s and "," in s:
        # 더 뒤에 나온 구분자가 소수점
        dec = "," if s.rfind(",") > s.rfind(".") else "."
        thousands = "." if dec == "," else ","
        s = s.replace(thousands, "").replace(dec, ".")
    else:
        for sep in (",", "."):
            if sep in s:
                # 구분자가 여러 번이거나 뒤에 정확히 3자리면 천 단위, 아니면 소수점
                if s.count(sep) > 1 or re.fullmatch(rf"\d{{1,3}}\{sep}\d{{3}}", s):
                    s = s.replace(sep, "")
                else:
                    s = s.replace(sep, ".")
    try:
        return Decimal(s)
    except InvalidOperation:
        return None


def extract_price(text, currency, allow_bare=False):
    """가격 문구에서 금액(Decimal)만 뽑는다. 못 읽으면 None.

    allow_bare=True 이면 '1980' 처럼 숫자만 있는 입력도 허용한다
    (사용자가 확인 화면에서 직접 입력한 경우에만 켜 둘 것).
    """
    currency = (currency or "").upper()
    if currency not in _SYMBOLS or not isinstance(text, str):
        return None
    text = unicodedata.normalize("NFKC", text)
    prefix, suffix = _SYMBOLS[currency]
    match = re.search(rf"(?:{prefix})\s*({_NUM})|({_NUM})\s*(?:{suffix})", text, re.I)
    if match:
        return _parse_number(match.group(1) or match.group(2))
    if allow_bare and re.fullmatch(rf"\s*{_NUM}\s*", text):
        return _parse_number(text.strip())
    return None


def _fetch_rate(currency):
    url = f"https://api.frankfurter.dev/v2/rate/{currency}/KRW"
    response = requests.get(url, timeout=10)
    response.raise_for_status()
    data = response.json(parse_float=Decimal)
    if not isinstance(data, dict):
        raise ValueError("환율 데이터 형식이 올바르지 않습니다.")
    try:
        rate = Decimal(str(data["rate"]))
        date = str(data["date"])
    except (KeyError, InvalidOperation, ValueError, TypeError):
        raise ValueError("환율 정보를 확인할 수 없습니다.")
    if not rate.is_finite() or rate <= 0:
        raise ValueError("환율 값이 올바르지 않습니다.")
    return rate, date


def convert_to_krw(amount, currency):
    """amount(Decimal)를 원화로 환산.

    반환: {amount, currency, rate, krw, date, source, fetched_at, stale}
    예외: ValueError(입력/환율 데이터 이상), requests.RequestException(API 실패 + 캐시 없음)
    """
    currency = (currency or "").upper()
    if currency not in CURRENCIES:
        raise ValueError("지원하지 않는 통화입니다.")
    amount = Decimal(str(amount))
    if not amount.is_finite() or amount < 0:
        raise ValueError("해외 상품 가격이 올바르지 않습니다.")

    now = time.time()
    cached = _rate_cache.get(currency)
    stale = False
    if cached and now - cached[0] < CACHE_TTL:
        fetched, rate, date = cached
    else:
        try:
            rate, date = _fetch_rate(currency)
            fetched = now
            _rate_cache[currency] = (fetched, rate, date)
        except (requests.RequestException, ValueError):
            if not cached:
                raise
            fetched, rate, date = cached  # 마지막으로 성공한 환율 사용
            stale = True

    krw = (amount * rate).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return {
        "amount": amount,
        "currency": currency,
        "rate": rate,
        "krw": krw,
        "date": date,
        "source": "Frankfurter",
        "fetched_at": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(fetched)),
        "stale": stale,
    }
