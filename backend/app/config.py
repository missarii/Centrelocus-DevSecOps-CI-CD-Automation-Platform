import os

def _bool(v, d=False):
    return str(v).lower() in ("1", "true", "yes") if v is not None else d

class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-change-me-in-production")
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", SECRET_KEY)
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", "sqlite:///securedevops.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    GITLAB_WEBHOOK_SECRET = os.getenv("GITLAB_WEBHOOK_SECRET", "")
    GITLAB_API_URL = os.getenv("GITLAB_API_URL", "https://gitlab.com/api/v4")
    GITLAB_TOKEN = os.getenv("GITLAB_TOKEN", "")  # service token fallback; per-repo tokens preferred
    REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    CELERY_BROKER_URL = REDIS_URL
    ALLOW_SIMULATED_DEPLOY = _bool(os.getenv("ALLOW_SIMULATED_DEPLOY"), False)
    AWS_REGION = os.getenv("AWS_REGION", "eu-west-1")
    JSON_SORT_KEYS = False
