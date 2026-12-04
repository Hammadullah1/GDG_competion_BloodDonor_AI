from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    gcp_project_id: str = ""
    gcp_region: str = "asia-south1"
    gemini_location: str = "global"
    gemini_model: str = ""
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_from_number: str = ""
    public_base_url: str = ""
    centre_name: str = "Fatimid Thalassemia Centre, Karachi"
    plan_run_secret: str = ""
    demo_phones: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
