"""How long each of the bridge's tasks holds the Pico each time it runs (GET /tasks; ?reset=1 starts again).

A measuring aid, 2026-12-22: the meters on the display need the Pico in the gaps between the amp's screens, and
something held it about 250 ms at a time. timed() stands between asyncio and a task's coroutine and times every
resumption; nothing else changes.
"""

import time

STATS = {}                      # name: [resumptions, total us, longest us]


def timed(name, coro):
    s = STATS.setdefault(name, [0, 0, 0])
    value, error = None, None
    while True:
        t0 = time.ticks_us()
        try:
            out = coro.throw(error) if error is not None else coro.send(value)
        except StopIteration as e:
            return e.value if e.args else None
        finally:
            dt = time.ticks_diff(time.ticks_us(), t0)
            s[0] += 1
            s[1] += dt
            if dt > s[2]:
                s[2] = dt
        value, error = None, None
        try:
            value = yield out
        except BaseException as e:      # cancellation, passed on
            error = e


async def handle(req, writer):
    from web import not_found, reply_json
    if req.method != "GET" or req.path != "/tasks":
        return await not_found(writer)
    if req.query.get("reset") == "1":
        for s in STATS.values():
            s[0] = s[1] = s[2] = 0
    await reply_json(writer, {k: {"runs": v[0], "total_ms": v[1] // 1000, "longest_ms": v[2] // 1000}
                              for k, v in STATS.items()})
