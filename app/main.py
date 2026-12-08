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
from html import escape as esc

import requests
import streamlit as st
import streamlit.components.v1 as components

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from judge.judge import judge_price
from ocr.team_interface import apply_user_confirmation, inspect_product_info
from price.price import CURRENCIES, convert_to_krw, extract_price
from search.search_products import lowest_same, search_products, to_korean_query

LOW_SCORE = 0.7  # ocr/team_interface.py 의 신뢰도 기준과 같은 값
THEME = "#3FA9F5"        # 메인 하늘색 (발표 PPT 색에 맞추려면 이 값과 .streamlit/config.toml 의 primaryColor만 바꾸세요)
THEME_DARK = "#1E7FC8"
THEME_LIGHT = "#EAF6FE"
INK = "#16324F"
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
    # 일본어·중국어 상품명은 한글 검색어로 번역해서 검색한다 (실패하면 원본 그대로)
    ko_query = to_korean_query(query)
    out["query"] = ko_query
    out["products"] = search_products(ko_query)
    return out


CSS = """
<style>
.block-container {padding-top: 4rem; max-width: 1100px;}
.hero {background: linear-gradient(135deg, %THEME%, #86CBF9); color: #fff;
       padding: 24px 28px; border-radius: 18px; margin-bottom: 16px;}
.hero h1 {color: #fff; margin: 0 0 6px 0; font-size: 1.8rem; padding: 0;}
.hero p {margin: 0; font-size: 1rem; opacity: .95;}
.step-row {display: flex; gap: 10px; margin: 6px 0 22px 0;}
.step {flex: 1; padding: 10px 12px; border-radius: 12px; background: %THEME_LIGHT%;
       color: #5B7A96; font-weight: 600; text-align: center; font-size: .92rem;}
.step.done {background: #CFE9FB; color: %INK%;}
.step.on {background: %THEME%; color: #fff;}
.sec {font-size: 1.15rem; font-weight: 800; color: %INK%; margin: 18px 0 8px 0;}
.sec span {color: %THEME_DARK%;}
div[data-testid="stMetricValue"] {color: %INK%;}
@media (max-width: 640px) {
  .block-container {padding: 4rem .8rem 3rem .8rem;}
  .hero {padding: 16px 16px; border-radius: 14px;}
  .hero h1 {font-size: 1.25rem;}
  .hero p {font-size: .88rem;}
  .step-row {gap: 6px;}
  .step {padding: 8px 4px; font-size: .8rem;}
}
</style>
"""


def inject_style():
    css = (CSS.replace("%THEME_LIGHT%", THEME_LIGHT).replace("%THEME_DARK%", THEME_DARK)
              .replace("%THEME%", THEME).replace("%INK%", INK))
    st.markdown(css, unsafe_allow_html=True)


def show_steps(stage):
    """stage: 1=사진, 2=인식 확인, 3=결과. 현재 단계를 한눈에 보여 준다."""
    names = ["① 사진", "② 확인", "③ 결과"]
    html = "".join(
        f'<div class="step {"on" if i + 1 == stage else "done" if i + 1 < stage else ""}">{n}</div>'
        for i, n in enumerate(names))
    st.markdown(f'<div class="step-row">{html}</div>', unsafe_allow_html=True)


PAGER_CSS = """
<style>
* {box-sizing: border-box;}
body {margin: 0; font-family: "Noto Sans KR","Malgun Gothic","Apple SD Gothic Neo",sans-serif; color: %INK%;}
.tabs {display: flex; gap: 8px; margin-bottom: 8px;}
.tab {flex: 1; padding: 10px 6px; border: 0; border-radius: 12px; background: %THEME_LIGHT%; color: #5B7A96;
      font-weight: 700; font-size: 15px; cursor: pointer;}
.tab.on {background: %THEME%; color: #fff;}
.hint {font-size: 12px; color: #5B7A96; margin: 0 2px 6px 2px;}
.sc {display: flex; overflow-x: auto; scroll-snap-type: x mandatory; scrollbar-width: none;
     -webkit-overflow-scrolling: touch;}
.sc::-webkit-scrollbar {display: none;}
.panel {flex: 0 0 100%; scroll-snap-align: start; height: 400px; overflow-y: auto; padding: 2px 2px 8px 2px;}
.card {border: 1px solid #D6E4F0; border-radius: 14px; padding: 14px; background: #fff; margin-bottom: 10px;}
.mall {font-size: 13px; color: #5B7A96; font-weight: 600;}
.badge {display: inline-block; padding: 2px 9px; border-radius: 999px; font-size: 11px; font-weight: 700;
        background: %THEME%; color: #fff; margin-left: 6px;}
.badge.alt {background: #E3EBF3; color: #4B6580;}
.pname {font-size: 14px; line-height: 1.4; margin: 6px 0;}
.price {font-size: 24px; font-weight: 800; margin: 2px 0 4px 0;}
.btn {display: block; text-align: center; padding: 9px 0; border-radius: 10px; border: 1px solid #C5DDF0;
      color: %INK%; text-decoration: none; font-weight: 600; font-size: 14px;}
.empty {color: #5B7A96; font-size: 14px; padding: 16px 4px;}
</style>
"""

PAGER_JS = """
<script>
const sc = document.getElementById('sc');
const tabs = Array.from(document.querySelectorAll('.tab'));
tabs.forEach((t, i) => t.addEventListener('click', () =>
  sc.scrollTo({left: i * sc.clientWidth, behavior: 'smooth'})));
sc.addEventListener('scroll', () => {
  const i = Math.round(sc.scrollLeft / sc.clientWidth);
  tabs.forEach((t, j) => t.classList.toggle('on', j === i));
});
</script>
"""


def card_html(p, same, is_best):
    """상품 카드 한 장. 검색 결과 글자는 모두 escape 해서 화면에 넣는다."""
    name = str(p["name"])
    name = name if len(name) <= 70 else name[:68] + "…"
    link = str(p["link"])
    href = link if link.startswith(("http://", "https://")) else "#"
    badge = '<span class="badge">최저가</span>' if is_best else ""
    tag = "동일상품" if same else "대체상품"
    alt = "" if same else " alt"
    return (f'<div class="card"><div class="mall">{esc(str(p["mall"]))} '
            f'<span class="badge{alt}">{tag}</span>{badge}</div>'
            f'<div class="pname">{esc(name)}</div>'
            f'<div class="price">{up(p):,.0f}원</div>'
            f'{pack_note(p)}'
            f'<a class="btn" href="{esc(href, quote=True)}" target="_blank" '
            f'rel="noopener noreferrer">바로가기</a></div>')


def up(p):
    """비교 기준 가격 = 낱개 가격(없으면 판매 총액)."""
    return p.get("unit_price", p["price"])


def pack_note(p):
    q = p.get("quantity", 1)
    if q and q > 1:
        return f'<div class="pname">낱개 기준 (총 {p["price"]:,.0f}원 / {q}개)</div>'
    return ""


def show_product_pager(same, alts, best):
    """동일상품 묶음 / 대체상품 묶음을 옆으로 넘기거나 탭을 눌러 전환하고,
    각 묶음 안에서는 아래로 스크롤해서 본다."""
    def panel(items, is_same):
        if not items:
            return '<div class="panel"><div class="empty">해당하는 상품이 없어요.</div></div>'
        return '<div class="panel">' + "".join(
            card_html(p, is_same, is_best=(is_same and p is best)) for p in items) + "</div>"

    css = (PAGER_CSS.replace("%THEME_LIGHT%", THEME_LIGHT).replace("%THEME%", THEME)
                    .replace("%INK%", INK))
    body = (f'<div class="tabs"><button class="tab on">동일상품 {len(same)}건</button>'
            f'<button class="tab">대체상품 {len(alts)}건</button></div>'
            f'<div class="hint">← 옆으로 넘기거나 위 버튼을 눌러 묶음을 바꿔요. 묶음 안에서는 아래로 스크롤해요.</div>'
            f'<div class="sc" id="sc">{panel(same, True)}{panel(alts, False)}</div>')
    components.html(css + body + PAGER_JS, height=500, scrolling=False)


def sec(title):
    st.markdown(f'<div class="sec">{title}</div>', unsafe_allow_html=True)


def show_result(res):
    """결과 화면 순서: 환산가 → 검색된 상품 → 최저가 → 차액 → 판단 보조 → 주의사항."""
    st.subheader("가격 비교·구매 판단")
    if res.get("error"):
        st.error(res["error"])
        return
    conv = res["conv"]
    krw = conv["krw"]
    products = res["products"]

    sec("환산가")
    st.metric(f"현지 가격 {conv['amount']:,} {conv['currency']} → 원화", f"{krw:,.0f}원")
    st.caption(f"환율 {conv['rate']} KRW/{conv['currency']} · 출처 {conv['source']} · "
               f"기준일 {conv['date']} · 조회 {conv['fetched_at']}")
    if conv["stale"]:
        st.warning("환율 API 연결에 실패해 마지막으로 성공한 환율을 사용했어요.")

    sec("검색된 상품")
    st.caption(f"검색어: {res['query']}")
    best = lowest_same(products) if products else None
    if not products:
        if not os.getenv("SERPAPI_API_KEY"):
            st.error("SERPAPI_API_KEY가 설정되지 않았어요. .env 파일을 확인하세요.")
        else:
            st.info("검색 결과가 없어요. 검색어를 바꾸거나, 터미널 로그에서 API 오류·호출 한도를 확인하세요.")
    else:
        same = sorted((p for p in products if p.get("type") == "same"), key=lambda p: up(p))
        alts = sorted((p for p in products if p.get("type") != "same"), key=lambda p: up(p))
        show_product_pager(same, alts, best)

    sec("최저가 (동일상품 기준)")
    if best is None:
        st.warning("동일한 상품을 찾지 못해 국내 가격과 비교할 수 없어요. 상품명을 바꿔 다시 시도해 보세요.")
    else:
        domestic = up(best)
        st.metric("국내 최저가 (낱개 기준)", f"{domestic:,.0f}원")
        if best.get("quantity", 1) > 1:
            st.caption(f"묶음 상품: 총 {best['price']:,.0f}원 ÷ {best['quantity']}개 = 낱개 {domestic:,.0f}원 (상품명으로 추정, 링크에서 확인)")
        st.caption(f"기준 상품: [{best['mall']}] {best['name']} ([바로가기]({best['link']}))")
        j = judge_price(krw, domestic)
        pct = (j["difference"] / Decimal(domestic) * 100) if domestic > 0 else Decimal(0)

        sec("차액 (국내 최저가 − 환산가)")
        st.metric("차액", f"{j['difference']:,.0f}원", f"국내가 대비 {pct:.1f}%", delta_color="off")

        sec("판단 보조")
        box = {"해외 구매 고려": st.success, "해외 구매 보류": st.error}.get(j["decision"], st.info)  # 초록 / 빨강
        box(f"### {j['decision']}\n{j['reason']}")

    sec("주의사항")
    st.info("배송비·세금·결제 수수료는 포함되지 않았습니다. 면세 한도 등은 관세청 공식 안내를 확인하세요.\n\n"
            "동일상품은 이름이 비슷한 상품이라, 용량·수량(묶음)이 다를 수 있어요. 링크에서 꼭 확인하세요.")


# ---------------------------------------------------------------- 화면 시작
NEW_NAME = "직접 입력"


def guess_currency(text):
    """가격 글자에서 통화를 추정한다. 못 찾으면 None (추정일 뿐이며 사용자가 고를 수 있다)."""
    for mark, code in (("元", "CNY"), ("円", "JPY"), ("¥", "JPY"), ("$", "USD"), ("€", "EUR")):
        if mark in (text or ""):
            return code
    return None


def pick_name(rid):
    v = ss[f"pick_{rid}"]
    if v != NEW_NAME:
        ss[f"name_{rid}"] = v


def pick_price(rid):
    ss[f"price_{rid}"] = ss[f"pickp_{rid}"]


def reset_all():
    for k in ("review", "result", "photo"):
        ss.pop(k, None)
    ss.step = 1


def go(n):
    ss.step = n


st.set_page_config(page_title="해외 여행 상품 가격 비교 시스템", page_icon="✈️", layout="centered")
inject_style()
st.markdown('<div class="hero"><h1>✈️ 해외 여행 상품 가격 비교</h1>'
            '<p>해외에서 본 상품을 사진으로 찍으면 원화로 환산해 국내 최저가와 비교해 드려요.</p></div>',
            unsafe_allow_html=True)
ss.setdefault("step", 1)
if ss.step > 1 and not ss.get("review"):
    ss.step = 1
show_steps(ss.step)

# ---- 1단계: 사진 -------------------------------------------------------
if ss.step == 1:
    st.subheader("사진을 올려 주세요")
    st.caption("상품명과 가격표가 함께 잘 보이게 찍어 주세요.")
    tab_up, tab_cam = st.tabs(["🖼️ 사진 업로드", "📷 사진 촬영"])
    with tab_up:
        up = st.file_uploader("상품 라벨이나 가격표 사진", type=["png", "jpg", "jpeg"],
                              label_visibility="collapsed")
    with tab_cam:
        shot = st.camera_input("사진 촬영", label_visibility="collapsed")
    picked = up or shot
    if picked:
        st.image(picked.getvalue(), width=260)
    go_ocr = st.button("글자 인식하기 →", type="primary", disabled=picked is None,
                       use_container_width=True)
    if go_ocr and picked is not None:
        ok = False
        try:
            with st.spinner("사진에서 글자를 읽는 중... (처음 실행하면 모델 다운로드로 오래 걸려요)"):
                ss.review = run_ocr(picked)
            ss.photo = picked.getvalue()
            ss.review_id = ss.get("review_id", 0) + 1
            ss.pop("result", None)
            ok = True
        except Exception as e:  # OCR 실패는 예외로 전달된다
            ss.pop("review", None)
            st.error(f"사진을 분석하지 못했어요. 다른 사진으로 시도해 주세요. ({type(e).__name__}: {e})")
        if ok:
            ss.step = 2
            st.rerun()

# ---- 2단계: 인식 결과 확인·수정 -------------------------------------------
elif ss.step == 2:
    review = ss.review
    rid = ss.review_id
    fields = review["fields"]
    cands = list(dict.fromkeys(review["product_name_candidates"]))
    default_name, default_price, price_cands = guess_defaults(review)
    nk, pk, bk, mk, hk, ck = (f"name_{rid}", f"price_{rid}", f"brand_{rid}",
                              f"model_{rid}", f"ko_{rid}", f"cur_{rid}")
    if nk not in ss:  # 처음 한 번만 추천값을 채운다 (이후엔 사용자가 고친 값 유지)
        ss[nk] = default_name
        ss[pk] = default_price
        ss[bk] = fields["brand"] or ""
        ss[mk] = fields["model"] or ""
        ss[hk] = ""
        ss[f"pick_{rid}"] = default_name if default_name in cands else (NEW_NAME if not cands else cands[0])
        if cands and ss[f"pick_{rid}"] != NEW_NAME:
            ss[nk] = ss[f"pick_{rid}"]
        g = guess_currency(default_price)
        codes = list(CURRENCIES)
        ss[ck] = next((f"{c} ({n})" for c, n in CURRENCIES.items() if c == g), f"{codes[0]} ({CURRENCIES[codes[0]]})")

    st.subheader("인식 결과를 확인해 주세요")
    if ss.get("photo"):
        st.image(ss.photo, width=150)
    if not review["ocr_lines"]:
        st.warning("글자를 읽지 못했어요. 아래 칸에 직접 입력해 주세요.")
    else:
        rows = [{"인식된 글자": r["text"], "신뢰도": round(r["score"], 2),
                 "확인": "⚠️ 낮음" if r["score"] < LOW_SCORE else ""} for r in review["ocr_lines"]]
        low = any(r["확인"] for r in rows)
        if low:
            st.warning(f"신뢰도 {LOW_SCORE} 미만 글자는 잘못 읽혔을 수 있어요. 꼭 확인해 주세요.")
        with st.expander("인식된 글자 전체 보기", expanded=False):
            st.dataframe(rows, hide_index=True)

    st.markdown('<div class="sec">상품명</div>', unsafe_allow_html=True)
    if cands:
        st.radio("인식된 상품명 후보 (눌러서 선택하면 아래 칸에 입력돼요)", cands + [NEW_NAME],
                 key=f"pick_{rid}", on_change=pick_name, args=(rid,))
    else:
        st.caption("상품명 후보를 찾지 못했어요. 아래 칸에 직접 입력해 주세요.")
    st.text_input("상품명 (필수)", key=nk)
    st.text_input("한글 상품명 (선택)", key=hk, placeholder="예: 아넷사 퍼펙트 UV 젤",
                  help="국내 쇼핑몰 검색에 쓰여요. 비우면 '브랜드 + 상품명'으로 검색해요.")

    st.markdown('<div class="sec">현지 가격</div>', unsafe_allow_html=True)
    if len(price_cands) > 1:
        ss.setdefault(f"pickp_{rid}", ss[pk] if ss[pk] in price_cands else price_cands[0])
        st.radio("인식된 가격 후보", price_cands, key=f"pickp_{rid}", horizontal=True,
                 on_change=pick_price, args=(rid,))
    c1, c2 = st.columns([3, 2])
    c1.text_input("현지 가격 (예: ¥1,980 / 1980円 / 1980)", key=pk)
    c2.selectbox("현지 통화", [f"{code} ({name})" for code, name in CURRENCIES.items()], key=ck)
    missing = review["missing_fields"]
    if missing:
        st.caption("자동으로 확정하지 못한 항목: " + ", ".join(missing))

    with st.expander("브랜드·모델명 (선택)"):
        st.text_input("브랜드", key=bk)
        st.text_input("모델명", key=mk)

    b1, b2 = st.columns([1, 2])
    b1.button("← 다시 찍기", on_click=reset_all, use_container_width=True)
    run = b2.button("가격 비교하기 →", type="primary", use_container_width=True)
    if run:
        done = False
        try:
            confirmed = apply_user_confirmation(
                fields, brand=ss[bk], product_name=ss[nk], model=ss[mk], price_text=ss[pk])
        except ValueError:
            st.error("상품명을 입력해 주세요.")
        else:
            query = ss[hk].strip() or " ".join(
                p for p in (confirmed["brand"], confirmed["product_name"]) if p)
            with st.spinner("환산하고 국내 가격을 검색하는 중..."):
                ss.result = run_pipeline(confirmed, query, ss[ck].split()[0])
            done = True
        if done:
            ss.step = 3
            st.rerun()

# ---- 3단계: 결과 ---------------------------------------------------------
else:
    if ss.get("result"):
        show_result(ss.result)
    b1, b2 = st.columns(2)
    b1.button("← 인식 결과 수정", on_click=go, args=(2,), use_container_width=True)
    b2.button("처음부터 다시", on_click=reset_all, type="primary", use_container_width=True)
