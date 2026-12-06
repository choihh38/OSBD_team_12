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

## 폴더 구조

| 폴더 | 역할 | 담당 |
|---|---|---|
| `ocr/` | 상품 사진에서 브랜드·상품명·모델명·가격 인식 (PaddleOCR, OpenCV 전처리) | A |
| `price/` | 가격 문구에서 금액 추출, 환율 API로 원화 환산 | B |
| `judge/` | 환산가와 국내가를 비교해 차액과 구매/보류 근거 산출 | B |
| `search/` | 국내 판매가 검색, 동일·대체상품 분류 | C |
| `app/` | Streamlit 사용자 화면, 전체 모듈 연결 | D |
| `samples/` | 테스트·검증용 상품 사진 | 전원 |
| `docs/` | 인터페이스 명세, 조사 결과, 실패 사례 등 문서 | 전원 |
| `tests/` | 단위 테스트 | 전원 |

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

## 사용 방법

1. 상품 라벨이나 가격표 사진을 올리고 현지 통화를 선택한 뒤 **사진 분석**을 누릅니다.
2. 인식된 글자를 확인하고, 신뢰도가 낮은 글자(⚠️)와 상품명·가격을 직접 고칩니다. 상품명은 필수입니다.
3. **확인하고 가격 비교**를 누르면 원화 환산가와 국내 판매가가 표로 나옵니다.
4. 마지막에 차액과 구매/보류 판단 근거가 표시됩니다. 배송비·세금·결제 수수료는 포함되지 않습니다.

## 테스트

```bash
python -m unittest discover -s tests
```

## 알려진 한계

- 반사, 기울임, 장식 글꼴에서는 OCR 오인식이 남아 있습니다.
- 상품명은 자동으로 확정하지 않으며, 사용자가 확인해야 합니다.
- `$`, `¥`는 여러 나라에서 쓰이므로 통화는 사용자가 직접 선택합니다.
- 국내가 검색은 SerpApi 월 호출 한도 안에서만 동작합니다.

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

## 팀원

| 담당 | 이름 | GitHub | 역할 |
|---|---|---|---|
| A | 채지원 | cojiwon | 인식(OCR) — `ocr` |
| B | 성영진 | hojin1169-web | 가격·판단 — `price`, `judge` |
| C | 강민지 | 강민지 | 검색·매칭 — `search` |
| D | 최현호 | choihh38 | 통합·인프라 — `app`, 저장소 관리 |

## 라이선스

이 프로젝트는 [MIT License](LICENSE)로 공개합니다.
사용한 오픈소스와 외부 서비스의 라이선스는 [docs/licenses.md](docs/licenses.md)를 참고하세요.

## 소요 시간 비교 실험

### 실험 상품
- 1번: 상품명 입력
- 2번: 상품명 입력
- 3번: 상품명 입력
- 4번: 상품명 입력
- 5번: 상품명 입력

### 실험 방법
- manual: 동일한 환율 앱과 네이버 쇼핑을 이용해 직접 검색한다.
- system: 팀에서 개발한 상품 가격 비교 앱을 이용한다.
- 시작 시점: 실험용 상품 사진을 받은 순간
- 종료 시점: 구매 또는 보류를 결정한 순간
- 측정 방법: 스톱워치를 사용하여 초 단위로 기록한다.
- 참여 인원: 팀원 4명
- 측정 횟수: 팀원당 5개 상품을 2가지 방식으로 측정한다.
- 측정 순서: 2명은 manual 먼저, 2명은 system 먼저 진행한다.
- 기록 위치: docs/validation/time_log.csv
- 총 측정 횟수: 40회

### 평가 지표
- 직접 검색 평균 소요 시간
- 시스템 사용 평균 소요 시간
- 평균 시간 단축률
