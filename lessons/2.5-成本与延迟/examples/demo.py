import asyncio
from decimal import Decimal
from time import perf_counter


def cost(input_tokens, cached_tokens, output_tokens, rates):
    fresh, cached, output = map(Decimal, rates)
    return ((input_tokens - cached_tokens) * fresh + cached_tokens * cached
            + output_tokens * output) / 1_000_000


async def batch(limit):
    gate = asyncio.Semaphore(limit)

    async def request():
        async with gate:
            await asyncio.sleep(0.04)

    start = perf_counter()
    await asyncio.gather(*(request() for _ in range(4)))
    return perf_counter() - start


if __name__ == "__main__":
    for model, rates in {"fast": ("0.50", "0.10", "2.00"), "slow": ("2", "0.40", "8")}.items():
        print(model, cost(1000, 600, 200, rates))
    for limit in (1, 2, 4):
        print(limit, round(asyncio.run(batch(limit)), 3))
