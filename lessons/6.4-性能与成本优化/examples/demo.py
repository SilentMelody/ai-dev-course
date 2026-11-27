from decimal import Decimal


def estimate(count, fast_share, fast_price, full_price, cache_hit):
    miss_cost = fast_share * fast_price + (1 - fast_share) * full_price
    return count * (1 - cache_hit) * miss_cost


if __name__ == "__main__":
    count = 1000
    full_price = Decimal("0.010")
    baseline = count * full_price
    routed = estimate(count, Decimal("0.50"), Decimal("0.005"), full_price, 0)
    optimized = estimate(count, Decimal("0.50"), Decimal("0.005"), full_price, Decimal("0.10"))
    print("baseline", baseline, "routed", routed, "optimized", optimized)
    print(f"模拟降本 {(1 - optimized / baseline):.1%}")
