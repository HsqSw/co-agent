from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://coagent:coagent@localhost:5432/coagent"
    redis_url: str = "redis://localhost:6379/0"
    stream_key: str = "coagent:events"


settings = Settings()
