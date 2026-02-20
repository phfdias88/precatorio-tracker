from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Database (SQLite para dev local, PostgreSQL para Docker/produção)
    DATABASE_URL: str = "sqlite+aiosqlite:///./precatorio.db"

    # JWT
    JWT_SECRET_KEY: str = "CHANGE_ME"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 60

    # App
    APP_ENV: str = "development"
    APP_DEBUG: bool = True
    DOMAIN: str = "localhost"

    model_config = {"env_file": ".env", "extra": "ignore"}


settings = Settings()
