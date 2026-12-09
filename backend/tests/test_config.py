import pytest
from pydantic import ValidationError

from app.core.config import DEV_JWT_SECRET, Settings


def test_cors_origins_parse_from_comma_separated_env(monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", "http://a.test, http://b.test ,")
    assert Settings(_env_file=None).cors_origins == ["http://a.test", "http://b.test"]


def test_blank_secret_falls_back_to_dev_default_outside_production(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "")
    monkeypatch.setenv("ENVIRONMENT", "development")
    assert Settings(_env_file=None).jwt_secret_key.get_secret_value() == DEV_JWT_SECRET


@pytest.mark.parametrize("secret", ["", DEV_JWT_SECRET, "too-short"])
def test_production_refuses_weak_or_default_secret(monkeypatch, secret):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("JWT_SECRET_KEY", secret)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_production_accepts_strong_secret(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("JWT_SECRET_KEY", "x" * 48)
    assert Settings(_env_file=None).is_production


def test_blank_redis_url_means_not_configured(monkeypatch):
    monkeypatch.setenv("REDIS_URL", "  ")
    assert Settings(_env_file=None).redis_url is None
