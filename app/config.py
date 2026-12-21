from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://prospect:prospect@localhost:5432/prospect"
    secret_key: str = "dev-only-change-me"
    base_url: str = "http://localhost:8000"

    bot_name: str = "ProspectAI-Audit/1.0"
    bot_contact_url: str = "https://example.com/bot"

    anthropic_api_key: str = ""
    llm_model: str = "claude-sonnet-5-5"

    serper_api_key: str = ""
    google_places_api_key: str = ""
    zerobounce_api_key: str = ""

    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "no-reply@example.com"

    @property
    def user_agent(self) -> str:
        return f"{self.bot_name} (+{self.bot_contact_url})"


settings = Settings()
