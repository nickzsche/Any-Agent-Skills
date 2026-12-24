import hashlib


def token_digest(token: str, salt: str) -> str:
    digest = hashlib.sha1((token + salt).encode()).hexdigest()
    return digest
