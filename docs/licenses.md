# 오픈소스·외부 서비스 라이선스 정리

확인일: 2026-12-06. 라이브러리는 PyPI 공식 페이지의 라이선스 표기를 기준으로 했고(최신 버전 기준),
외부 서비스는 각 공식 사이트의 안내를 기준으로 했다. 팀이 실제로 설치한 버전은
`docs/ocr_environment.txt`와 `requirements.txt`를 따른다. 법률 자문이 아니며, 배포 전에 각 공식 문서를 다시 확인한다.

## 이 프로젝트의 라이선스

MIT License (`LICENSE` 파일). 아래 의존 라이브러리가 모두 MIT, BSD, Apache-2.0 등 허용형(permissive) 라이선스라서
프로젝트 코드를 MIT로 공개하는 데 충돌이 없다고 판단했다.

## 사용 라이브러리 (`requirements.txt`)

| 라이브러리 | 용도 | 라이선스 (PyPI 표기) |
|---|---|---|
| streamlit | 화면 | Apache-2.0 |
| paddlepaddle | OCR 엔진 | Apache Software License (Apache-2.0) |
| paddleocr | OCR | Apache License 2.0 |
| opencv-python | 이미지 처리 | Apache 2.0 (포함된 서드파티 구성요소는 별도, 아래 참고) |
| rapidfuzz | 상품명 유사도 | MIT |
| requests | HTTP 호출 | Apache-2.0 |
| python-dotenv | `.env` 읽기 | BSD-3-Clause |
| pytest | 테스트 | MIT |
| pandas | 검증 자료 취합 | BSD-3-Clause |
| matplotlib | 그래프 | matplotlib 라이선스 (Python Software Foundation 라이선스 계열) |
| google-genai | Gemini 분류 | Apache-2.0 |

주의할 점
- OpenCV 파이썬 패키지는 FFmpeg 등 서드파티 구성요소를 포함하며 일부는 LGPL이다. 세부 목록은
  opencv-python 저장소의 `LICENSE-3RD-PARTY.txt`에 있다. 우리는 OpenCV를 수정하지 않고 라이브러리로만 사용한다.
- `paddleocr`와 `paddlepaddle`이 추가로 가져오는 하위 의존 라이브러리의 라이선스는 이 표에 포함하지 않았다.
- Docker 이미지에는 `python:3.12-slim` 베이스와 Debian 패키지(libgl1, libglib2.0-0, libgomp1)가 들어간다.
  이미지를 배포할 경우 이들 구성요소의 라이선스도 적용된다.

## 외부 서비스

| 서비스 | 용도 | 이용 조건 요약 | 비고 |
|---|---|---|---|
| Frankfurter (api.frankfurter.dev) | 환율 | API 키 불필요. 소프트웨어는 MIT. 환율 데이터는 ECB 등 제공 기관의 참고 환율이며, 기관별 약관이 있으면 그것이 적용됨 | 화면에 출처와 기준일을 표시함 |
| SerpApi | 국내가 검색 | 무료 플랜 월 250회, 시간당 50회. 이용 약관은 https://serpapi.com/legal | 앱은 안전하게 월 200회로 제한(`SERPAPI_MONTHLY_LIMIT`) |
| Google Gemini API | 동일/대체상품 분류 (선택) | 공식 이용 약관과 요금·한도는 Google AI Studio 문서를 확인 (이번에 조사하지 못함) | 키가 없으면 RapidFuzz로 대체 |

## 확인하지 못한 항목
- Gemini API의 정확한 약관과 무료 한도
- PaddleOCR이 내려받는 OCR 모델 파일(가중치)의 별도 라이선스 표기
- SerpApi가 가져오는 네이버 쇼핑 결과의 재사용 조건 (결과를 화면에 표시하고 판매처 링크를 그대로 제공하는 용도로만 사용함)
- 사진 데이터: 검증용 사진은 인터넷에서 수집한 캡처이며 저작권은 원 저작자에게 있다. 저장소에 포함된 사진은 평가 목적의 소량이다.
