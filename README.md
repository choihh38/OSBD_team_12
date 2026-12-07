# 해외 여행 상품 가격 비교 시스템

> OSBD 12팀
>
> 여행지에서 상품 사진을 찍어 올리면 OCR로 상품 정보와 가격을 인식하고,
> 현지 가격을 원화로 환산해 국내 판매가와 비교한 뒤 **구매 / 보류**를 근거와 함께 알려줍니다.

## 주요 흐름

```
사진 업로드 → OCR 인식 → 사용자 확인·수정 → 원화 환산 → 국내가 검색 → 구매/보류 판단
```

OCR 결과는 틀릴 수 있으므로, 사용자가 상품명·가격을 확인하고 고친 뒤에만 검색합니다.

## 모듈 구조

```
OSBD_team_12/
├── app/
│   └── main.py              # Streamlit 화면, 전체 모듈 연결 (D)
├── ocr/
│   ├── reader.py            # PaddleOCR로 글자와 신뢰도 읽기, 모델 1회 로드 (A)
│   ├── team_interface.py    # 상품 정보 후보 추출, 사용자 확인 반영 (A)
│   ├── product_info.py      # OCR 결과에서 브랜드·상품명 후보 만들기 (A)
│   └── preprocess_clahe.py  # CLAHE 전처리 (A)
├── price/
│   └── price.py             # 가격 문구 파싱, 환율 조회와 원화 환산, 환율 캐시 (B)
├── judge/
│   └── judge.py             # 환산가와 국내가 비교, 구매/보류 근거 (B)
├── search/
│   ├── search_products.py   # SerpApi 검색, 결과 정제, 동일/대체상품 분류 (C)
│   └── ai_search_test.py    # Gemini 분류 (C)
├── scripts/
│   └── summarize_results.py # 검증 결과 취합과 그래프 (D)
├── tests/                   # 단위 테스트
├── docs/                    # 인터페이스, 검증 결과, 실패 사례, 라이선스
├── samples/                 # 테스트·검증용 사진
├── Dockerfile
└── requirements.txt
```

## 모듈 인터페이스

자세한 반환 형식은 [`docs/interface.md`](docs/interface.md)를 봅니다.

| 모듈 | 함수 | 반환 |
|---|---|---|
| ocr | `inspect_product_info(image_path)` | 브랜드·상품명·모델·가격 문구와 후보, OCR 글자별 신뢰도 |
| ocr | `apply_user_confirmation(fields, **수정값)` | 사용자가 확인한 4개 필드 |
| price | `extract_price(text, currency)` | 금액(`Decimal`) 또는 `None` |
| price | `convert_to_krw(amount, currency)` | 환산 금액, 환율, 기준일, 출처, 조회 시각 |
| search | `search_products(product_name)` | `[{name, price, link, source, type, ...}]` |
| judge | `judge_price(foreign_krw, domestic_krw)` | 차액, 구매/보류 판단, 근거 문구 |

## 설치 및 실행

**요구 사항:** Python 3.10 ~ 3.12 (3.13 이상에서는 `paddlepaddle`이 설치되지 않습니다)

```bash
# 1. 저장소 받기
git clone https://github.com/choihh38/OSBD_team_12.git
cd OSBD_team_12

# 2. 가상환경 만들고 켜기
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# 3. 라이브러리 설치
pip install -r requirements.txt

# 4. API 키 설정 (.env에 실제 키 입력)
cp .env.example .env

# 5. 실행 (반드시 프로젝트 루트에서)
streamlit run app/main.py
```

### `.env` 설정

| 키 | 용도 | 비고 |
|---|---|---|
| `SERPAPI_API_KEY` | 국내가 검색 (SerpApi) | 필수. 없으면 검색 결과가 비어 있음 |
| `GEMINI_API_KEY` | 동일/대체상품 분류 (Gemini) | 선택. 없으면 RapidFuzz 유사도로 분류 |

환율은 Frankfurter API를 사용하며 키가 필요 없습니다. `.env`는 GitHub에 올라가지 않습니다.

> 처음 실행하면 PaddleOCR 모델을 내려받느라 시간이 걸리고 인터넷 연결이 필요합니다.

## Docker로 실행

파이썬을 따로 설치하지 않고 실행할 수 있습니다. Docker가 필요합니다.

```bash
docker build -t osbd12 .
docker run --rm -p 8501:8501 --env-file .env osbd12
```

브라우저에서 http://localhost:8501 을 엽니다.

- `.env` 파일은 이미지에 들어가지 않고 실행할 때만 전달됩니다. 값에는 따옴표를 붙이지 않습니다.
- 첫 빌드는 PaddlePaddle 설치와 OCR 모델 다운로드로 오래 걸립니다.
- 컨테이너를 종료하면 검색 캐시가 사라져 같은 검색도 API를 다시 호출합니다.

## 사용 방법

1. 상품 라벨이나 가격표 사진을 올리고 현지 통화를 선택한 뒤 **사진 분석**을 누릅니다.
2. 인식된 글자를 확인하고, 신뢰도가 낮은 글자(⚠️)와 상품명·가격을 직접 고칩니다. 상품명은 필수입니다.
   OCR이 찾은 상품명·가격 후보는 입력칸에 미리 채워지지만 확정된 값이 아니므로 반드시 확인합니다.
3. **확인하고 가격 비교**를 누르면 원화 환산가와 국내 판매가가 표로 나옵니다.
4. 마지막에 차액과 구매/보류 판단 근거가 표시됩니다. 배송비·세금·결제 수수료는 포함되지 않습니다.

## 테스트

```bash
python -m unittest discover -s tests
```

## 검증 결과 (13주차)

인터넷 수집 캡처 사진 18장(JPY 6, USD 6, EUR 3, CNY 3), 검색 상품 10개, 팀원 4명 측정 기준입니다.
표본이 작아 통계적 결론이 아닌 참고 자료입니다. 자료는 [`docs/validation/`](docs/validation/)에 있습니다.

| 항목 | 결과 |
|---|---|
| OCR 상품명 일치 | 전처리 없음 4/18 (22.2%), CLAHE 5/18 (27.8%) |
| OCR 가격 일치 | 두 방식 모두 12/18 (66.7%) — 실패 6장은 모두 USD·EUR 사진 |
| 동일상품 발견 (검색) | 임계값 70: 4/10, 80: 2/10, 90: 2/10 |
| 소요 시간 | 수동·앱이 모두 성공한 12쌍 기준 평균 103.7초 → 61.2초 (단축률 40.9%) |

- 소요 시간 측정은 20쌍 중 8쌍에서 검색이 실패해 12쌍만 비교했습니다.
- 가격 일치율은 OCR이 읽은 글자 안에 정답 숫자가 있는지로 채점한 값이며, 앱이 입력칸에 자동으로 채우는 비율과는 다릅니다.
- 실패 원인과 사례는 [`docs/failures.md`](docs/failures.md)에 정리했습니다.

## 알려진 한계

- 반사, 기울임, 장식 글꼴에서는 OCR 오인식이 남아 있습니다.
- 미국·유럽 가격표처럼 센트를 작게 쓰는 형식은 소수점이 누락되기 쉽습니다.
- 상품명은 자동으로 확정하지 않으며, 사용자가 확인해야 합니다.
- `$`, `¥`는 여러 나라에서 쓰이므로 통화는 사용자가 직접 선택합니다.
- 지원 통화는 JPY, CNY, USD, EUR입니다.
- 국내가 검색은 SerpApi 월 호출 한도 안에서만 동작하며, 검색 오류와 결과 없음을 화면에서 구분하지 못합니다.
- 해외 한정 상품은 국내에서 같은 상품을 찾지 못할 수 있습니다.

## 소요 시간 비교 실험

### 실험 상품

1. 긴비스 타벳코 베이비 비스킷
2. 네슬레 킷캣 오토나노아마사 딸기맛
3. 에이미스 칠레 레예노 캐서롤
4. 퍼실 파워 바스 세탁세제 20회분
5. 슈커 플러스 민감성 케어 치약

### 데이터 구성

- 참여 인원: 4명
- 실험 상품: 5개
- 직접 검색(manual): 이전 측정 기록 20개
- 수정된 앱(system): 새로운 측정 기록 20개
- 총 기록: 40개
- 기록 파일: docs/validation/time_log.csv
- 상품 목록: docs/validation/time_products.csv
- 이전 기록: docs/validation/time_log_legacy.csv

### 실험 결과

- 직접 검색 성공: 12/20 (60%)
- 수정된 앱 검색 성공: 8/20 (40%)
- 두 방식 모두 성공한 비교 대상: 8쌍
- 직접 검색 평균: 89.125초
- 수정된 앱 평균: 53.75초
- 평균 시간 단축률: 39.69%

### 분석 방법과 한계

성공 여부는 time_log.csv의 note를 기준으로 구분한다.
검색에 실패한 기록은 성공 시간 평균에서 제외한다.
시간 단축률은 동일한 사람과 상품에 대해
두 방식 모두 성공한 경우만 비교한다.

직접 검색은 이전 실험 기록이며 앱 검색은 수정된 앱의 기록이다.
따라서 두 방식의 측정 조건이 완전히 같았는지 확인이 필요하다.
현재 시간 단축률은 잠정 비교값이며,
최종 성능 검증에는 동일한 조건의 재측정이 필요할 수 있다.

검색에 실패해도 실제 측정한 시간은 보존한다.
판매 링크가 확인되지 않은 항목은 빈칸으로 남긴다.

## 협업 규칙

- `main`에 직접 push하지 않고, **내 브랜치 → PR → 리뷰 후 머지**
- 브랜치 이름: `feature/모듈명` (예: `feature/ocr`, `feature/price`)
- 작업 시작 전 `git pull`, 작업 후 **작게 자주** 커밋
- 할 일은 GitHub Issues에 등록하고 끝나면 닫기
- API 키는 `.env`에만 저장하고 **절대 커밋하지 않기**
- AI가 만든 코드는 반드시 직접 실행해서 확인

## 일정

| 주차 | 단계 | 목표 |
|---|---|---|
| 9~10주 | 재현 | 환경 구축, PaddleOCR 데모 재현, 모듈별 최소 기능, 인터페이스 확정 |
| 11~12주 | 개선·통합 | "사진 → 인식 → 환산 → 국내가 비교" 전체 흐름 완성 |
| 13주 | 검증 | 인식률, 검색 정확도, 수동 대비 소요 시간 측정, 실패 사례 기록 |
| 14~15주 | 문서화·발표 | Docker, README, 라이선스 정리, 데모 안정화, 보고서와 발표 |

## 팀원과 기여

| 담당 | 이름 | GitHub | 기여 |
|---|---|---|---|
| A | 채지원 | cojiwon | OCR 모듈(`ocr/`), OCR 상품 정보 후보 추출, CLAHE 전처리, OCR 인식률 평가 |
| B | 성영진 | hojin1169-web | 가격 추출·환율 환산(`price/`), 구매 판단(`judge/`), 소요 시간 측정과 분석 |
| C | 강민지 | 강민지 | 국내가 검색(`search/`), 동일·대체상품 분류, 검색 정확도 평가 |
| D | 최현호 | choihh38 | 통합 화면(`app/`), 저장소 관리, price 모듈 통합, Docker, 검증 결과 취합, 실패 사례·라이선스 정리 |

## 라이선스

이 프로젝트는 [MIT License](LICENSE)로 공개합니다.
사용한 오픈소스와 외부 서비스의 라이선스는 [docs/licenses.md](docs/licenses.md)를 참고하세요.
