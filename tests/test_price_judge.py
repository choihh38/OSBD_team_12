
import pytest
from decimal import Decimal

from price.price import extract_price
from judge.judge import judge_price

# 1. 일본 가격 추출
def test_japan():
    result = extract_price("¥3,000", "JPY")
    assert result == Decimal("3000")

# 2. 중국 가격 추출
def test_china():
    result = extract_price("¥150", "CNY")
    assert result == Decimal("150")

# 3. 미국 가격 추출
def test_usa():
    result = extract_price("$29.99", "USD")
    assert result == Decimal("29.99")

# 4. 유럽 가격 추출
def test_europe():
    result = extract_price("€15,50", "EUR")
    assert result == Decimal("15.50")

# 5. 해외 상품이 저렴한 경우
def test_foreign_cheaper():
    result = judge_price(28000, 35000)

    assert result["decision"] == "해외 구매 고려"
    assert result["difference"] == 7000

# 6. 국내 상품이 저렴한 경우
def test_domestic_cheaper():
    result = judge_price(38000, 35000)

    assert result["decision"] == "해외 구매 보류"
    assert result["difference"] == 3000

# 7. 가격이 같은 경우
def test_equal_price():
    result = judge_price(35000, 35000)

    assert result["decision"] == "가격 동일"
    assert result["difference"] == 0

# 8. 잘못된 가격 입력
def test_negative_price():
    with pytest.raises(ValueError):
        judge_price(-1000, 35000)
