from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg2://parking:parking@localhost:5432/parking"
    redis_url: str = "redis://localhost:6379/0"

    secret_key: str = "change-me"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    admin_email: str = "admin@example.com"
    admin_password: str = "admin12345"
    admin_phone: str = ""

    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_sms_from: str = ""
    twilio_whatsapp_from: str = "whatsapp:+14155238886"

    alert_interval_seconds: int = 60
    default_max_hours: float = 4.0
    capacity_alert_threshold: float = 0.9


settings = Settings()
