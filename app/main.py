"""해외 여행 상품 가격 비교 - Streamlit 화면 (통합).

실행: 프로젝트 루트에서  streamlit run app/main.py
흐름: 사진 업로드 → OCR → 사용자 확인·수정 → 원화 환산 → 국내가 검색 → 구매/보류 판단
"""
import os
import pathlib
import re
import sys
import tempfile
from decimal import Decimal

import requests
import streamlit as st

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from judge.judge import judge_price
from ocr.team_interface import apply_user_confirmation, inspect_product_info
from price.price import CURRENCIES, convert_to_krw, extract_price
from search.search_products import lowest_same, search_products

LOW_SCORE = 0.7  # ocr/team_interface.py 의 신뢰도 기준과 같은 값
ss = st.session_state


def run_ocr(uploaded):
    """업로드 파일을 임시 파일로 저장해 OCR을 한 번 실행한다."""
    suffix = pathlib.Path(uploaded.name).suffix or ".jpg"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(uploaded.getvalue())
    try:
        return inspect_product_info(tmp.name)
    finally:
        os.remove(tmp.name)

def guess_defaults(review):
    """입력칸에 미리 채울 추천값. OCR 후보일 뿐이며 사용자가 확인·수정해야 한다."""
    fields = review["fields"]
    cands = review["product_name_candidates"]
    name = fields["product_name"] or (cands[0] if cands else "")
    price = fields["price_text"] or ""
    price_cands = []
    for r in review["ocr_lines"]:
        t = r["text"]
        digits = re.sub(r"\D", "", t)
        if (len(digits) >= 2 and set(digits) != {"0"}
                and re.fullmatch(r"[¥$€]?\s*\d[\d.,]*\s*(円|元|JPY|CNY|USD|EUR)?", t)):
            price_cands.append(t)
    if not price and price_cands:
        price = max(price_cands, key=lambda t: sum(c.isdigit() for c in t))
    return name, price, price_cands

def run_pipeline(fields, query, currency):
    """가격 추출 → 환산 → 국내가 검색. 화면에 쓸 결과 dict를 돌려준다."""
    out = {"fields": fields, "query": query, "currency": currency}
    amount = extract_price(fields["price_text"] or "", currency, allow_bare=True)
    if amount is None or amount <= 0:
        out["error"] = "가격을 읽지 못했어요. 가격 칸에 ¥1,980 또는 1980 처럼 입력해 주세요."
        return out
    try:
        out["conv"] = convert_to_krw(amount, currency)
    except requests.RequestException as e:
        out["error"] = f"환율 API에 연결하지 못했어요. 잠시 후 다시 시도해 주세요. ({e})"
        return out
    except ValueError as e:
        out["error"] = f"환율 처리 오류: {e}"
        return out
    out["products"] = search_products(query)
    return out


def show_judgement(krw, products):
    st.subheader("4. 구매 / 보류 판단")
    best = lowest_same(products)
    if best is None:
        st.warning("동일한 상품을 찾지 못해 국내 가격과 비교할 수 없어요. 검색어를 바꿔 다시 시도해 보세요.")
        return
    domestic = best["price"]
    j = judge_price(krw, domestic)
    pct = (j["difference"] / Decimal(domestic) * 100) if domestic > 0 else Decimal(0)
    c1, c2, c3 = st.columns(3)
    c1.metric("환산가", f"{krw:,.0f}원")
    c2.metric("국내 최저가(동일상품)", f"{domestic:,.0f}원")
    c3.metric("차액", f"{j['difference']:,.0f}원", f"국내가 대비 {pct:.1f}%", delta_color="off")
    box = {"해외 구매 고려": st.success, "해외 구매 보류": st.warning}.get(j["decision"], st.info)
    box(f"**{j['decision']}** — {j['reason']}")
    st.caption(f"기준 상품: [{best['mall']}] {best['name']} ([바로가기]({best['link']}))")
    st.caption("※ 배송비·세금·결제 수수료는 포함되지 않았습니다. 면세 한도 등은 관세청 공식 안내를 확인하세요.")


def show_result(res):
    st.divider()
    st.subheader("3. 환산 및 국내가 비교")
    if res.get("error"):
        st.error(res["error"])
        return
    conv = res["conv"]
    krw = conv["krw"]
    st.metric(f"현지 가격 {conv['amount']:,} {conv['currency']} → 원화", f"{krw:,.0f}원")
    st.caption(f"환율 {conv['rate']} KRW/{conv['currency']} · 출처 {conv['source']} · "
               f"기준일 {conv['date']} · 조회 {conv['fetched_at']}")
    if conv["stale"]:
        st.warning("환율 API 연결에 실패해 마지막으로 성공한 환율을 사용했어요.")

    products = res["products"]
    st.markdown(f"**🛒 국내 온라인 가격** (검색어: `{res['query']}`)")
    if not products:
        if not os.getenv("SERPAPI_API_KEY"):
            st.error("SERPAPI_API_KEY가 설정되지 않았어요. .env 파일을 확인하세요.")
        else:
            st.info("검색 결과가 없어요. 검색어를 바꾸거나, 터미널 로그에서 API 오류·호출 한도를 확인하세요.")
        return
    st.dataframe(
        [{"상품명": p["name"],
          "가격(원)": p["price"],
          "구분": "동일상품" if p.get("type") == "same" else "대체상품",
          "판매처": p["mall"],
          "링크": p["link"]} for p in products],
        column_config={"링크": st.column_config.LinkColumn("링크", display_text="바로가기"),
                       "가격(원)": st.column_config.NumberColumn(format="%d")},
        hide_index=True,
    )
    show_judgement(krw, products)


# ---------------------------------------------------------------- 화면 시작
st.set_page_config(page_title="해외 여행 상품 가격 비교 시스템", layout="centered")
st.title("✈️ 해외 여행 상품 가격 비교 시스템")
st.write("해외에서 본 상품 사진을 올리면 원화로 환산해 국내 최저가와 비교해 드려요.")

st.subheader("1. 사진과 통화 선택")
uploaded = st.file_uploader("상품 라벨이나 가격표 사진", type=["png", "jpg", "jpeg"])
label = st.selectbox("현지 통화", [f"{code} ({name})" for code, name in CURRENCIES.items()])
currency = label.split()[0]
if uploaded:
    st.image(uploaded, width=300)

if st.button("📷 사진 분석", type="primary"):
    if uploaded is None:
        st.error("사진을 먼저 업로드해 주세요.")
    else:
        try:
            with st.spinner("사진에서 글자를 읽는 중... (처음 실행하면 모델 다운로드로 오래 걸려요)"):
                ss.review = run_ocr(uploaded)
            ss.review_id = ss.get("review_id", 0) + 1
            ss.pop("result", None)
        except Exception as e:  # OCR 실패는 예외로 전달된다
            ss.pop("review", None)
            st.error(f"사진을 분석하지 못했어요. 다른 사진으로 시도해 주세요. ({type(e).__name__}: {e})")

review = ss.get("review")
if review:
    rid = ss.review_id
    fields = review["fields"]
    st.subheader("2. 인식 결과 확인·수정")
    if not review["ocr_lines"]:
        st.warning("글자를 읽지 못했어요. 아래 칸에 직접 입력해 주세요.")
    else:
        rows = [{"인식된 글자": r["text"], "신뢰도": round(r["score"], 2),
                 "확인": "⚠️ 낮음" if r["score"] < LOW_SCORE else ""} for r in review["ocr_lines"]]
        if any(r["확인"] for r in rows):
            st.warning(f"신뢰도 {LOW_SCORE} 미만 글자는 잘못 읽혔을 수 있어요. 꼭 확인해 주세요.")
        with st.expander("OCR 원문 보기", expanded=any(r["확인"] for r in rows)):
            st.dataframe(rows, hide_index=True)
    if review["product_name_candidates"]:
        st.caption("상품명 후보(자동 확정되지 않아요): " + " / ".join(review["product_name_candidates"]))
    default_name, default_price, price_cands = guess_defaults(review)
    missing = review["missing_fields"]
    if missing:
        st.caption("자동으로 확정하지 못한 항목: " + ", ".join(missing)
                   + " (아래 칸의 추천값을 확인하고 고쳐 주세요)")
    if price_cands:
        st.caption("가격 후보: " + " / ".join(price_cands))

    with st.form("confirm"):
        brand = st.text_input("브랜드", fields["brand"] or "", key=f"brand_{rid}")
        name = st.text_input("상품명 (필수)", default_name, key=f"name_{rid}")
        model = st.text_input("모델명", fields["model"] or "", key=f"model_{rid}")
        price_text = st.text_input("현지 가격 (예: ¥1,980 / 1980円 / 1980)",
                                   default_price, key=f"price_{rid}")
        query_in = st.text_input("국내 검색어 (비우면 '브랜드 상품명'으로 검색)", key=f"query_{rid}")
        submitted = st.form_submit_button("✅ 확인하고 가격 비교", type="primary")

    if submitted:
        try:
            confirmed = apply_user_confirmation(
                fields, brand=brand, product_name=name, model=model, price_text=price_text)
        except ValueError:
            st.error("상품명을 입력해 주세요.")
        else:
            query = query_in.strip() or " ".join(
                p for p in (confirmed["brand"], confirmed["product_name"]) if p)
            with st.spinner("환산하고 국내 가격을 검색하는 중..."):
                ss.result = run_pipeline(confirmed, query, currency)

if ss.get("result"):
    show_result(ss.result)
