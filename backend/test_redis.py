import redis

r = redis.Redis(host='localhost', port=6379, db=0, decode_responses=True)

try:
    print("ping:", r.ping())
    r.set('test_key', 'hello', ex=60)
    print("get:", r.get('test_key'))
    print("keys:", r.keys('*'))
except Exception as e:
    print("ERROR:", e)
