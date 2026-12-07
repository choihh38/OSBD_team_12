"""검증 결과 취합 + 그래프 (13주차, D 담당).

실행(프로젝트 루트에서):  python scripts/summarize_results.py
입력: docs/validation/ 의 CSV 3개 (없는 파일은 건너뜀)
출력: docs/validation/summary.csv, docs/validation/figures/*.png
"""
import pathlib

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
VAL = ROOT / "docs" / "validation"
FIG = VAL / "figures"

# 한글 폰트가 있으면 한글, 없으면 영어 라벨을 쓴다 (글자 깨짐 방지)
_KOREAN = {"NanumGothic", "Malgun Gothic", "AppleGothic", "Noto Sans CJK KR", "NanumBarunGothic"}
_found = _KOREAN & {f.name for f in font_manager.fontManager.ttflist}
if _found:
    plt.rcParams["font.family"] = sorted(_found)[0]
    plt.rcParams["axes.unicode_minus"] = False
KO = bool(_found)


def L(ko, en):
    return ko if KO else en


def load(name):
    path = VAL / name
    if not path.is_file():
        print(f"[건너뜀] {name} 없음")
        return None
    df = pd.read_csv(path)
    print(f"[읽음] {name}: {len(df)}행")
    return df


def check(df, name, cols):
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise SystemExit(f"{name}에 열이 없어요: {missing}")


def main():
    FIG.mkdir(parents=True, exist_ok=True)
    rows = []  # summary.csv 로 저장할 (구분, 항목, 값)

    # 1) 인식률 (A): ocr_eval.csv  열: image, preprocess, name_ok, price_ok
    ocr = load("ocr_eval.csv")
    if ocr is not None:
        check(ocr, "ocr_eval.csv", ["image", "preprocess", "name_ok", "price_ok"])
        g = ocr.groupby("preprocess")[["name_ok", "price_ok"]].mean() * 100
        for prep, r in g.iterrows():
            rows += [("인식률", f"상품명 일치율({prep})", round(r["name_ok"], 1)),
                     ("인식률", f"가격 일치율({prep})", round(r["price_ok"], 1))]
        ax = g.rename(columns={"name_ok": L("상품명", "Product name"),
                               "price_ok": L("가격", "Price")}).plot.bar(rot=0)
        ax.set_ylabel(L("일치율 (%)", "Match rate (%)"))
        ax.set_xlabel(L("전처리", "Preprocess"))
        ax.set_ylim(0, 100)
        ax.set_title(L("OCR 인식률", "OCR accuracy"))
        plt.tight_layout(); plt.savefig(FIG / "ocr_accuracy.png", dpi=150); plt.close()

    # 2) 검색 정확도 (C): search_eval.csv  열: product, threshold, found_same
    se = load("search_eval.csv")
    if se is not None:
        check(se, "search_eval.csv", ["product", "threshold", "found_same"])
        g = se.groupby("threshold")["found_same"].mean() * 100
        for th, v in g.items():
            rows.append(("검색", f"동일상품 발견율(임계값 {th})", round(v, 1)))
        ax = g.plot.bar(rot=0)
        ax.set_ylabel(L("동일상품 발견율 (%)", "Same-product found (%)"))
        ax.set_xlabel(L("유사도 임계값", "Similarity threshold"))
        ax.set_ylim(0, 100)
        ax.set_title(L("검색 정확도", "Search accuracy"))
        plt.tight_layout(); plt.savefig(FIG / "search_accuracy.png", dpi=150); plt.close()

    # 3) 소요 시간 (B): time_log.csv  열: person, product_no, method(manual/system), seconds
    tl = load("time_log.csv")
    if tl is not None:
        check(tl, "time_log.csv", ["person", "product_no", "method", "seconds"])
        # seconds 가 비어 있으면(검색 실패) 제외하고, 수동·시스템 둘 다 성공한 쌍만 비교한다.
        tl["seconds"] = pd.to_numeric(tl["seconds"], errors="coerce")
        check(tl, "time_log.csv", ["note"])
        tl.loc[tl["note"].astype(str).str.strip() != "성공", "seconds"] = float("nan")
        wide = tl.pivot_table(index=["person", "product_no"], columns="method",
                              values="seconds", aggfunc="first")
        if {"manual", "system"} <= set(wide.columns):
            total = tl[["person", "product_no"]].drop_duplicates().shape[0]
            pairs = wide.dropna(subset=["manual", "system"])
            if pairs.empty:
                print("[경고] 수동·시스템이 모두 성공한 쌍이 없어요.")
            else:
                m, sy = pairs["manual"].mean(), pairs["system"].mean()
                cut = (m - sy) / m * 100
                rows += [("소요시간", f"비교 가능한 쌍(전체 {total}쌍 중)", len(pairs)),
                         ("소요시간", "수동 평균(초)", round(m, 1)),
                         ("소요시간", "시스템 평균(초)", round(sy, 1)),
                         ("소요시간", "단축률(%)", round(cut, 1))]
                fig, ax = plt.subplots()
                bars = ax.bar([L("수동", "Manual"), L("시스템", "System")], [m, sy])
                ax.bar_label(bars, fmt="%.1f")
                ax.set_ylabel(L("평균 소요 시간 (초)", "Average time (s)"))
                ax.set_title(L(f"소요 시간 비교 (n={len(pairs)}, 단축률 {cut:.1f}%)",
                               f"Time comparison (n={len(pairs)}, -{cut:.1f}%)"))
                plt.tight_layout(); plt.savefig(FIG / "time_comparison.png", dpi=150); plt.close()
        else:
            print("[경고] time_log.csv 의 method 에 manual 과 system 이 모두 있어야 해요.")

    if rows:
        out = pd.DataFrame(rows, columns=["구분", "항목", "값"])
        out.to_csv(VAL / "summary.csv", index=False, encoding="utf-8-sig")
        print("\n" + out.to_string(index=False))
        print(f"\n저장: {VAL / 'summary.csv'}, {FIG}")
    else:
        print("취합할 CSV가 없어요.")


if __name__ == "__main__":
    main()
