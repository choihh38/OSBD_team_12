"""
국내 상품 검색 모듈
SerpApi의 Naver 검색 결과(쇼핑 영역)를 이용한다.
링크와 가격은 API가 준 값을 그대로 사용한다.

사용:
    from search_products import search_products
    items = search_products("로지텍 MX Master 3S")
    # [{name, price, link, source, type, ...}, ...]  (최대 5개)
"""

import os
import re
import json
import time
import html
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

import requests
from dotenv import load_dotenv

load_dotenv()

SERPAPI_KEY = os.getenv("SERPAPI_API_KEY")
SERPAPI_URL = "https://serpapi.com/search.json"

MAX_RESULTS = 5
CACHE_TTL = 3600  # 1시간
CACHE_DIR = Path(os.getenv("SEARCH_CACHE_DIR", ".search_cache"))
# 호출 횟수 기록은 캐시를 지워도 남도록 별도 폴더에 둔다.
QUOTA_DIR = Path(os.getenv("SEARCH_QUOTA_DIR", ".search_quota"))
# SerpApi 무료 플랜은 월 250회. 여유를 두고 기본 200회로 제한한다.
MONTHLY_LIMIT = int(os.getenv("SERPAPI_MONTHLY_LIMIT", "200"))
# 상품명 유사도(0~100)가 이 값 이상이면 동일 상품으로 본다 (Gemini 분류 실패 시 대체용)
SAME_THRESHOLD = int(os.getenv("SAME_THRESHOLD", "70"))


def _cache_path(name):
    safe = re.sub(r"[^\w가-힣]+", "_", name.strip().lower())[:80]
    return CACHE_DIR / f"{safe}.json"


def _quota_path():
    return QUOTA_DIR / f"serpapi_quota_{date.today().strftime('%Y-%m')}.txt"


def _use_quota():
    """SerpApi 호출 1회를 기록한다. 한도를 넘으면 False."""
    QUOTA_DIR.mkdir(parents=True, exist_ok=True)
    path = _quota_path()
    try:
        used = int(path.read_text())
    except Exception:
        used = 0
    if used >= MONTHLY_LIMIT:
        return False
    path.write_text(str(used + 1))
    return True


def _valid_url(url):
    """검색 API에서 반환된 URL 형식 확인"""
    if not isinstance(url, str):
        return False

    parsed = urlparse(url)

    return (
        parsed.scheme in ("http", "https")
        and bool(parsed.netloc)
    )


def _to_price(value):
    """가격을 정수로 변환"""
    if isinstance(value, (int, float)):
        return int(value)

    if isinstance(value, str):
        numbers = re.sub(r"[^\d]", "", value)
        return int(numbers) if numbers else 0

    return 0


def _clean_source(value):
    """판매처 문자열 정리. '판매처 64', 광고 문구만 있으면 '네이버 쇼핑'으로 대체."""
    text = html.unescape(str(value or ""))
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"광고\s*(안내)?", "", text)
    text = text.strip(" :·|-\n\t")
    if not text or re.fullmatch(r"판매처\s*\d*\s*(곳|개)?", text):
        return "네이버 쇼핑"
    return text


# ---------------------------------------------------------------- 외국어 상품명 → 한글 검색어
_HANGUL = re.compile(r"[가-힣]")
_FOREIGN = re.compile(r"[\u3040-\u30ff\u3400-\u9fff]")  # 일본어 가나 + 한자(중국어/일본어)


def to_korean_query(text):
    """일본어·중국어 상품명을 한국 쇼핑몰에서 쓰는 한글 상품명으로 번역한다. (Gemini)

    - 이미 한글이 있거나 일본어/중국어가 없으면 그대로 돌려준다.
    - API 키가 없거나 번역에 실패하면 원본을 그대로 돌려준다. (검색은 계속 진행)
    - 같은 문장은 파일로 저장해 두고 다시 부르지 않는다.
    """
    text = str(text or "").strip()
    if not text or _HANGUL.search(text) or not _FOREIGN.search(text):
        return text

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return text

    import hashlib
    path = CACHE_DIR / f"tr_{hashlib.sha1(text.encode('utf8')).hexdigest()[:16]}.json"
    try:
        if path.exists():
            return json.loads(path.read_text(encoding="utf8"))["ko"]
    except (OSError, ValueError, KeyError):
        pass

    prompt = (
        "다음은 일본어 또는 중국어로 된 상품명이다. 한국 쇼핑몰에서 이 상품을 찾을 때 쓰는 "
        "한글 검색어로 바꿔라.\n"
        "- 브랜드는 한국에서 통용되는 표기를 쓴다. (예: キットカット -> 킷캣)\n"
        "- 맛, 용량, 수량 숫자는 그대로 유지한다.\n"
        "- 설명 없이 검색어 한 줄만 출력한다.\n\n"
        f"상품명: {text}"
    )
    try:
        from google import genai
        client = genai.Client(api_key=api_key)
        resp = client.models.generate_content(
            model=os.getenv("GEMINI_MODEL", "gemini-flash-latest"), contents=prompt)
        ko = (resp.text or "").strip().splitlines()[0].strip(" \t\"'`") if (resp.text or "").strip() else ""
    except Exception as e:
        print(f"[search] 번역을 건너뜁니다: {e}")
        return text

    if not ko or len(ko) > 100 or not _HANGUL.search(ko):
        return text
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"src": text, "ko": ko}, ensure_ascii=False), encoding="utf8")
    except OSError:
        pass
    return ko


# ---------------------------------------------------------------- 묶음 수량 / 낱개 가격
MAX_PACK = 30  # 이보다 큰 숫자는 묶음 수량이 아니라 내용물 개수 등으로 보고 무시한다
_PACK_WORD = r"(?:개|봉지|봉|팩|병|통|캔|박스|세트|ea|pcs)"
_WEIGHT = r"\d+(?:\.\d+)?\s*(?:kg|g|ml|l)(?![a-z])"


def parse_quantity(name):
    """상품명에서 '같은 상품이 몇 개 묶였는지'(묶음 수량)를 읽는다. 못 찾으면 1.

    - '2개', '6봉', '100gx10개', '110g x 6봉 묶음', '1+1' 처럼 판매 단위가 몇 개인지 나타내면 수량으로 본다.
    - '7개입', '42개입'은 상품 한 개 안의 내용물 개수일 수 있어 기본은 1로 본다.
      다만 '100g 12개입'처럼 앞에 용량이 있으면 100g짜리 12개 묶음으로 본다.
    - 이름만으로 확실히 알 수 없는 경우가 있어 결과는 추정이다. 링크에서 확인하도록 안내한다.
    """
    text = str(name or "").lower()
    found = []  # (위치, 수량)

    # 1+1, 2+1 (증정 포함)
    for m in re.finditer(r"(?<![\w+])(\d)\s*\+\s*(\d)(?![\w+])", text):
        found.append((m.start(), int(m.group(1)) + int(m.group(2))))

    # 100gx10, 110g x 6봉
    for m in re.finditer(r"\d\s*(?:kg|g|ml|l)\s*[x×*]\s*(\d{1,2})(?!\d)", text):
        found.append((m.start(), int(m.group(1))))

    # 2개, 6봉, 3팩, 2세트 ('개입'은 제외)
    for m in re.finditer(r"(?<![\d.])(\d{1,2})\s*" + _PACK_WORD + r"(?!입)", text):
        found.append((m.start(), int(m.group(1))))

    # 앞에 용량이 있는 'N개입' / 'N입' 은 묶음으로 본다
    for m in re.finditer(r"(?<![\d.])(\d{1,2})\s*(?:개입|입)", text):
        if re.search(_WEIGHT, text[:m.start()]):
            found.append((m.start(), int(m.group(1))))

    found = [(pos, q) for pos, q in found if 1 <= q <= MAX_PACK]
    return min(found)[1] if found else 1


def _with_unit_price(products):
    """각 상품에 quantity(묶음 수량)와 unit_price(낱개 가격)를 넣는다. price는 판매 총액 그대로 둔다."""
    out = []
    for p in products:
        q = parse_quantity(p.get("name"))
        out.append({**p, "quantity": q, "unit_price": int(round(p["price"] / q))})
    return out


def _fetch_products(keyword):
    """SerpApi를 통해 네이버 쇼핑 상품 검색"""

    if not SERPAPI_KEY:
        raise RuntimeError("SERPAPI_API_KEY가 설정되지 않았습니다.")

    if not _use_quota():
        raise RuntimeError(
            f"SerpApi 월 호출 한도({MONTHLY_LIMIT}회)를 넘었습니다."
        )

    params = {
        "engine": "naver",
        "where": "nexearch",
        "query": keyword,
        "device": "desktop",
        "api_key": SERPAPI_KEY
    }

    response = requests.get(
        SERPAPI_URL,
        params=params,
        timeout=20
    )

    response.raise_for_status()

    data = response.json()

    if data.get("error"):
        raise RuntimeError(data["error"])

    results = data.get("shopping_results", [])

    products = []
    seen = set()

    for item in results:

        name = html.unescape(
            re.sub(r"<[^>]+>", "", str(item.get("title", "")))
        ).strip()

        price = _to_price(
            item.get("price") or item.get("coupon_price")
        )

        link = item.get("link", "")

        source = _clean_source(item.get("stores"))

        # 상품명, 가격, 링크가 없는 항목은 제외
        if not name or price <= 0 or not _valid_url(link):
            continue

        # 중복 상품 제거
        key = (name, price, source)

        if key in seen:
            continue

        seen.add(key)

        products.append({
            "name": name,
            "price": price,
            "link": link,  # API가 반환한 URL 그대로 사용
            "source": source,
            "mall": source,  # docs/interface.md 의 키 이름(mall)과 맞춤
            "type": "unknown",
            "image": item.get("thumbnail"),
            "rating": item.get("rating"),
            "reviews": item.get("reviews"),
            "shipping": item.get("shipping"),
            "sponsored": item.get("sponsored", False)
        })

        if len(products) >= MAX_RESULTS:
            break

    return products


def _fuzzy_classify(products, keyword):
    """RapidFuzz 유사도로 동일/대체 분류 (Gemini 분류를 못 쓸 때의 대체 수단)."""
    try:
        from rapidfuzz import fuzz
    except ImportError:
        return products

    result = []
    for p in products:
        if p.get("type") in ("same", "alternative"):
            result.append(p)
            continue
        score = fuzz.token_set_ratio(keyword.lower(), p["name"].lower())
        result.append({
            **p,
            "type": "same" if score >= SAME_THRESHOLD else "alternative"
        })
    return result


def _classify(products, keyword):
    """Gemini 분류 후, 분류되지 않은 항목은 RapidFuzz로 보완"""

    try:
        try:
            from .ai_search_test import classify_products
        except ImportError:
            from ai_search_test import classify_products

        products = classify_products(keyword, products)
    except Exception as e:
        print(f"[search] Gemini 분류를 건너뜁니다: {e}")

    return _fuzzy_classify(products, keyword)


def _needs_classify(products):
    return any(p.get("type") not in ("same", "alternative") for p in products)


def lowest_same(products):
    """동일 상품(same) 중 낱개 가격이 가장 싼 항목 1개. 없으면 None.
    구매 판단용 최저가는 대체상품이 아니라 동일 상품만으로 계산해야 한다."""
    same = [p for p in products if p.get("type") == "same"]
    # 묶음 상품은 낱개 가격(unit_price)으로 비교한다. 없으면 판매 총액(price).
    return min(same, key=lambda p: p.get("unit_price", p["price"])) if same else None


def _save_cache(path, products):
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(products, ensure_ascii=False),
        encoding="utf-8"
    )


def search_products(product_name, use_cache=True, retries=1,
                    classify=True):

    product_name = (product_name or "").strip()

    if not product_name:
        return []

    path = _cache_path(product_name)

    # 캐시 확인 (분류까지 끝난 결과를 저장해 두므로 Gemini를 다시 부르지 않는다)
    if use_cache and path.exists():
        if time.time() - path.stat().st_mtime < CACHE_TTL:
            try:
                products = json.loads(
                    path.read_text(encoding="utf-8")
                )

                if classify and _needs_classify(products):
                    products = _classify(products, product_name)
                    _save_cache(path, products)

                return _with_unit_price(products)

            except Exception:
                pass

    # 검색 API 호출
    for attempt in range(retries + 1):

        try:
            products = _fetch_products(product_name)

            if classify and products:
                products = _classify(products, product_name)

            if use_cache and products:
                _save_cache(path, products)

            return _with_unit_price(products)

        except Exception as e:
            print(
                f"[search] 오류 ({attempt + 1}회차): {e}"
            )

            # 한도 초과나 키 누락은 재시도해도 같으므로 바로 종료
            if "한도" in str(e) or "SERPAPI_API_KEY" in str(e):
                break

            time.sleep(1.5)

    return []


if __name__ == "__main__":

    import sys

    keyword = " ".join(sys.argv[1:]) or "무선 키보드"

    start = time.time()

    results = search_products(keyword)

    for i, item in enumerate(results, 1):

        print(f"\n{i}. {item['name']}")
        print(f"   가격: {item['price']:,}원 (낱개 {item['unit_price']:,}원 / {item['quantity']}개)")
        print(f"   판매처: {item['source']}")
        print(f"   구분: {item['type']}")
        print(f"   링크: {item['link']}")

    print(f"\n검색 결과: {len(results)}개")
    print(f"소요 시간: {time.time() - start:.1f}초")
