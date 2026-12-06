
import csv
import math
from pathlib import Path
from statistics import mean

people = ["채지원", "성영진", "최현호", "강민지"]
path = Path(__file__).with_name("time_log.csv")

with path.open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

expected = {
    (p, str(n), m)
    for p in people
    for n in range(1, 6)
    for m in ("manual", "system")
}

data = {}

for r in rows:
    key = (
        r["person"].strip(),
        r["product_no"].strip(),
        r["method"].strip()
    )

    if key not in expected or key in data:
        raise SystemExit(f"중복 또는 잘못된 기록: {key}")

    status = (r["note"] or "").strip()

    if status not in ("성공", "검색실패"):
        raise SystemExit(f"상태 오류: {key}")

    value = (r["seconds"] or "").strip()

    try:
        seconds = float(value) if value else None
    except ValueError:
        raise SystemExit(f"시간 형식 오류: {key}")

    if seconds is not None:
        if not math.isfinite(seconds) or seconds <= 0:
            raise SystemExit(f"시간 값 오류: {key}")

    if status == "성공" and seconds is None:
        raise SystemExit(f"성공 기록의 시간이 없음: {key}")

    data[key] = (seconds, status)

if set(data) != expected:
    raise SystemExit(
        f"누락된 기록: {sorted(expected - set(data))}"
    )

print(f"기록 개수: {len(data)}/40")

for method, title in [
    ("manual", "직접 검색"),
    ("system", "우리 앱")
]:
    successes = [
        data[(p, str(n), method)][0]
        for p in people
        for n in range(1, 6)
        if data[(p, str(n), method)][1] == "성공"
    ]

    count = len(successes)

    print(
        f"{title}: 성공 {count}/20 "
        f"({count / 20 * 100:.1f}%), "
        f"실패 {20 - count}/20"
    )

    if successes:
        print(f"성공 평균: {mean(successes):.2f}초")

pairs = [
    (
        data[(p, str(n), "manual")][0],
        data[(p, str(n), "system")][0]
    )
    for p in people
    for n in range(1, 6)
    if data[(p, str(n), "manual")][1] == "성공"
    and data[(p, str(n), "system")][1] == "성공"
]

if pairs:
    manual_avg = mean(x for x, y in pairs)
    system_avg = mean(y for x, y in pairs)

    difference = manual_avg - system_avg
    reduction = difference / manual_avg * 100

    print(f"비교 가능한 쌍: {len(pairs)}/20")
    print(f"직접 검색 평균: {manual_avg:.2f}초")
    print(f"앱 평균: {system_avg:.2f}초")
    print(f"평균 단축 시간: {difference:.2f}초")
    print(f"시간 단축률: {reduction:.2f}%")
