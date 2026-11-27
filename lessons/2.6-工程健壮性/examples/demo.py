import asyncio
from collections import Counter


async def request_job(job_id, gate):
    attempts = 0
    try:
        async with asyncio.timeout(0.25):
            for _ in range(3):
                attempts += 1
                async with gate:
                    await asyncio.sleep(0.005)
                    temporary = job_id % 3 == 0 and attempts == 1
                if not temporary:
                    return "ok", attempts
                await asyncio.sleep(0.01 * (2 ** (attempts - 1)))
            return "failed", attempts
    except TimeoutError:
        return "timeout", attempts


async def main():
    gate = asyncio.Semaphore(4)
    outcomes = await asyncio.gather(*(request_job(i, gate) for i in range(16)))
    print(Counter(status for status, _ in outcomes))
    print("尝试次数", sum(attempts for _, attempts in outcomes))


if __name__ == "__main__":
    asyncio.run(main())
