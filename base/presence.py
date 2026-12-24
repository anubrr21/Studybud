import asyncio
import time
from weakref import WeakKeyDictionary

from django.conf import settings

LIFE = 300
RENEW = 120

_memory = {}
_clients = WeakKeyDictionary()


def _redis():
    loop = asyncio.get_running_loop()
    if loop not in _clients:
        from redis import asyncio as aioredis
        _clients[loop] = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
    return _clients[loop]


async def _put(key, member, until):
    if not settings.REDIS_URL:
        _memory.setdefault(key, {})[member] = until
        return
    async with _redis().pipeline(transaction=False) as p:
        p.zadd(key, {member: until})
        p.zremrangebyscore(key, 0, time.time())
        p.expire(key, 5 * 3600)
        await p.execute()


async def _drop(key, member):
    if not settings.REDIS_URL:
        return _memory.get(key, {}).pop(member, None) is not None
    return bool(await _redis().zrem(key, member))


async def _all(key):
    now = time.time()
    if not settings.REDIS_URL:
        return {m: until for m, until in _memory.get(key, {}).items() if until > now}
    return dict(await _redis().zrangebyscore(key, now, '+inf', withscores=True))


async def join(space, user_id, connection):
    await _put(f'sb:here:{space}', f'{user_id}:{connection}', time.time() + LIFE)


async def leave(space, user_id, connection):
    await _drop(f'sb:here:{space}', f'{user_id}:{connection}')


async def people(space):
    return {int(m.split(':')[0]) for m in await _all(f'sb:here:{space}')}


async def stay(space, user_id, connection):
    while True:
        await asyncio.sleep(RENEW)
        await join(space, user_id, connection)


async def focus(user_id, ends_ms):
    if ends_ms:
        await _put('sb:focus', str(user_id), ends_ms / 1000)
        return True
    return await _drop('sb:focus', str(user_id))


async def focusing():
    return {int(m): int(until * 1000) for m, until in (await _all('sb:focus')).items()}
