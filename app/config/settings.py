from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # Twilio credentials
    twilio_account_sid: str
    twilio_auth_token: str
    twilio_phone_number: str

    # Application settings
    app_host: str = "localhost"
    app_port: int = 8000
    webhook_base_url: str

    # File paths
    customers_file: str = "data/customers.json"
    call_status_file: str = "data/call_status.json"
    recordings_dir: str = "data/recordings/"

    # Audio settings
    recording_timeout: int = 30
    max_recording_duration: int = 60
    audio_format: str = "wav"

    # Call settings
    max_call_attempts: int = 3
    call_retry_delay: int = 300  # seconds

    # Language settings
    default_language: str = "hi"  # Hindi
    default_voice: str = "Google.hi-IN-Standard-A"  # Hindi voice

    # AI Provider settings
    llm_provider: str = "novita"
    transcription_provider: str = "deepgram"

    # Deepgram settings
    deepgram_api_key: Optional[str] = None
    deepgram_model: str = "nova-2"
    deepgram_language: str = "en-US"

    # Novita settings
    novita_api_key: Optional[str] = None
    novita_llm_model: str = "meta-llama/llama-3.1-8b-instruct"

    # OpenAI settings
    openai_api_key: Optional[str] = None
    
    class Config:
        env_file = ".env"
        case_sensitive = False


settings = Settings()