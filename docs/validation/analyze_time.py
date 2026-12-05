
import csv
from pathlib import Path
from statistics import mean

# 팀원 4명
people = ["채지원", "성영진", "강민지", "최현호"]

# CSV 파일 위치
file_path = Path(__file__).with_name("time_log.csv")

# 측정 데이터 읽기
with open(file_path, "r", encoding="utf-8-sig", newline="") as f:
    reader = csv.DictReader(f)
    rows = list(reader)

# 정상적으로 필요한 조합 40개 생성
expected = {
    (person, str(no), method)
    for person in people
    for no in range(1, 6)
    for method in ("manual", "system")
}

results = {}

for row in rows:
    try:
        key = (
            row["person"].strip(),
            row["product_no"].strip(),
            row["method"].strip()
        )
        seconds = float(row["seconds"])
    except (KeyError, ValueError, TypeError, AttributeError):
        raise SystemExit("CSV 입력값을 확인하세요.")

    if key not in expected:
        raise SystemExit(f"잘못된 측정 조합: {key}")

    if key in results:
        raise SystemExit(f"중복 측정 기록: {key}")

    if not (0 < seconds < float("inf")):
        raise SystemExit(f"시간 값 오류: {key}")

    results[key] = seconds

missing = expected - set(results)

print("===== 측정 데이터 확인 =====")
print(f"현재 기록: {len(results)}/40")

if missing:
    print("아직 누락된 측정이 있습니다.")
    for item in sorted(missing):
        print("누락:", item)
    raise SystemExit("40개 측정 완료 후 결과를 계산하세요.")

# 평균 시간 계산
manual = [
    results[(person, str(no), "manual")]
    for person in people
    for no in range(1, 6)
]

system = [
    results[(person, str(no), "system")]
    for person in people
    for no in range(1, 6)
]

manual_avg = mean(manual)
system_avg = mean(system)

difference = manual_avg - system_avg
reduction = difference / manual_avg * 100

print("\n===== 전체 시간 비교 =====")
print(f"직접 검색 평균: {manual_avg:.2f}초")
print(f"앱 사용 평균: {system_avg:.2f}초")
print(f"평균 시간 차이: {difference:.2f}초")
print(f"시간 단축률: {reduction:.2f}%")

print("\n===== 팀원별 평균 =====")

for person in people:
    m = mean([
        results[(person, str(no), "manual")]
        for no in range(1, 6)
    ])
    s = mean([
        results[(person, str(no), "system")]
        for no in range(1, 6)
    ])
    print(f"{person}: 직접 {m:.2f}초 / 앱 {s:.2f}초")
