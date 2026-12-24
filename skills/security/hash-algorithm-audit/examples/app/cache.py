import hashlib

CACHE = {}


def cache_key(url: str) -> str:
    key = hashlib.md5(url.encode()).hexdigest()
    return key
