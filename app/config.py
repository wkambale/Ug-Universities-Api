from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str
    ADMIN_TOKEN: str
    SECRET_KEY: str
    ENVIRONMENT: str = "production"

    model_config = SettingsConfigDict(env_file=".env")  # only used in local dev


settings = Settings()  # type: ignore[call-arg]
