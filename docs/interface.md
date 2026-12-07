# 12주차 모듈 인터페이스 (실제 코드 기준)

앱(`app/main.py`)은 아래 함수만 사용한다. 모든 실행은 프로젝트 루트에서 한다.

## 전체 흐름

사진 → `inspect_product_info` → 사용자 확인·수정(`apply_user_confirmation`)
→ `extract_price` → `convert_to_krw` → `search_products` → `lowest_same` → `judge_price`

## ocr (A) — `ocr/team_interface.py`

| 함수 | 입력 | 반환 |
|---|---|---|
| `inspect_product_info(image_path)` | 이미지 경로 | dict (아래) |
| `apply_user_confirmation(fields, **수정값)` | `fields`, brand/product_name/model/price_text | 4개 키 dict. product_name이 비면 `ValueError` |

`inspect_product_info` 반환 키:
- `fields`: `{brand, product_name, model, price_text}` (값은 str 또는 None)
- `product_name_candidates`: 상품명 후보 목록 (자동 확정하지 않음)
- `missing_fields`: 못 찾은 필드 이름 목록
- `ocr_lines`: `[{text, score}]` — score 0.7 미만이면 화면에서 강조
- 그 외: `brand_candidates`, `model_candidates`, `price_candidates`, `variant_candidates`, `volume_candidates`, `ambiguous_fields`, `evidence`, `needs_confirmation`

OCR 실패(파일 없음, 읽기 실패 등)는 예외로 전달되며 앱이 메시지로 안내한다.

## price (B) — `price/price.py`

| 함수 | 입력 | 반환 |
|---|---|---|
| `extract_price(text, currency, allow_bare=False)` | 가격 문구, 통화코드(JPY/CNY/USD/EUR) | 금액(`Decimal`) 또는 `None` |
| `convert_to_krw(amount, currency)` | 금액(`Decimal`), 통화코드 | dict (아래) |

`convert_to_krw` 반환: `{amount, currency, rate, krw, date, source, fetched_at, stale}`
- `krw`: 원 단위로 반올림한 `Decimal`
- `date`: 환율 기준일, `fetched_at`: 조회 시각, `source`: "Frankfurter"
- `stale`: API 실패로 마지막 성공 환율(캐시)을 썼으면 `True`
- 예외: `ValueError`(입력·환율 데이터 이상), `requests.RequestException`(API 실패 + 캐시 없음)
- 환율은 통화별로 1시간 캐시한다.
- `¥`은 JPY/CNY 공용이므로 통화는 사용자가 화면에서 직접 선택한다.

## search (C) — `search/search_products.py`

| 함수 | 입력 | 반환 |
|---|---|---|
| `search_products(product_name)` | 검색어 | `[{name, price, link, source, mall, type, quantity, unit_price, ...}]` (최대 5개, 실패·없음은 `[]`) |
| `lowest_same(products)` | 위 목록 | `type == "same"` 중 낱개 가격이 가장 싼 1개 또는 `None` |

- `type`: `same`(동일상품) / `alternative`(대체상품)
- `price`는 원 단위 정수(판매 총액), `mall`과 `source`는 같은 값
- 선택 키 `quantity`, `unit_price`: `search_products`가 결과마다 채우지만, 없는 목록도 받을 수 있도록 앱과 `lowest_same`은 없으면 `quantity=1`, `unit_price=price`로 본다.
  - `quantity`: 상품명에서 읽은 묶음 수량(정수, 못 찾으면 1). `2개`, `6봉`, `100gx10`, `1+1`처럼 판매 단위가 몇 개인지 나타내는 표현만 수량으로 보고, 용량 없는 `7개입`은 내용물 개수로 보아 1로 둔다. 1~30만 인정한다.
  - `unit_price`: `price ÷ quantity`를 반올림한 낱개 가격(원, 정수)
  - 이름만으로 추정한 값이라 틀릴 수 있으므로 화면은 링크에서 확인하라고 안내한다.
- 검색 실패와 결과 없음 모두 `[]`이다. 앱은 `SERPAPI_API_KEY` 유무로만 구분한다.

## judge (B) — `judge/judge.py`

| 함수 | 입력 | 반환 |
|---|---|---|
| `judge_price(foreign_krw, domestic_krw)` | 환산가, 국내 최저가 | `{decision, difference, saving_rate, reason}` |

- `decision`: "해외 구매 고려" / "해외 구매 보류" / "가격 동일"
- `difference`: 차액(원, 절대값), `saving_rate`: 해외가 쌀 때만 값이 있고 아니면 0
- 앱은 차액 퍼센트(국내가 대비)를 별도로 계산해 표시한다.
- 배송비·세금·결제 수수료는 포함하지 않는다.
