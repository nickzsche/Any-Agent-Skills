import os

DATABASE_URL = os.environ["DATABASE_URL"]
STRIPE_SECRET_KEY = os.getenv("STRIPE_SECRET_KEY")


def connect():
    return os.environ.get("DATABASE_URL", "sqlite://")
