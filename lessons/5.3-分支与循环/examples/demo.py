import asyncio


async def check(name, draft):
    await asyncio.sleep(0.01)
    return name, bool(draft.get(name))


async def flow(draft, decision=None):
    reviewed = dict(await asyncio.gather(check("text", draft), check("source", draft)))
    if not all(reviewed.values()):
        return "revise", reviewed
    if decision is None:
        return "waiting", reviewed
    if decision == (draft["version"], "approve"):
        return "published_locally", reviewed
    return "stopped", reviewed


if __name__ == "__main__":
    draft = {"version": 2, "text": "图书馆周报", "source": "week-2"}
    for decision in (None, (1, "approve"), (2, "approve"), (2, "reject")):
        print(decision, asyncio.run(flow(draft, decision)))
