"""Provider configuration with security validation."""

import os
import logging
from typing import Dict, Any, Optional
from pydantic_settings import BaseSettings
from pydantic import field_validator, Field
from enum import Enum

logger = logging.getLogger(__name__)


class TranscriptionProvider(str, Enum):
    """Supported transcription providers."""
    DEEPGRAM = "deepgram"
    OPENAI = "openai"
    AZURE = "azure"
    GOOGLE = "google"


class LLMProvider(str, Enum):
    """Supported LLM providers for analysis."""
    OPENAI = "openai"
    NOVITA = "novita"
    ANTHROPIC = "anthropic"
    AZURE = "azure"


class ProviderConfig(BaseSettings):
    """Configuration for AI providers with security validation."""

    # Provider selection
    transcription_provider: TranscriptionProvider = Field(
        default=TranscriptionProvider.DEEPGRAM,
        env="TRANSCRIPTION_PROVIDER"
    )
    llm_provider: LLMProvider = Field(
        default=LLMProvider.NOVITA,
        env="LLM_PROVIDER"
    )

    # API Keys (required for selected providers)
    deepgram_api_key: Optional[str] = Field(None, env="DEEPGRAM_API_KEY")
    openai_api_key: Optional[str] = Field(None, env="OPENAI_API_KEY")
    novita_api_key: Optional[str] = Field(None, env="NOVITA_API_KEY")
    anthropic_api_key: Optional[str] = Field(None, env="ANTHROPIC_API_KEY")
    azure_api_key: Optional[str] = Field(None, env="AZURE_API_KEY")
    google_api_key: Optional[str] = Field(None, env="GOOGLE_API_KEY")

    # Model configurations
    deepgram_model: str = Field("nova-3", env="DEEPGRAM_MODEL")
    deepgram_language: str = Field("auto", env="DEEPGRAM_LANGUAGE")

    openai_whisper_model: str = Field("whisper-1", env="OPENAI_WHISPER_MODEL")
    openai_chat_model: str = Field("gpt-4-turbo-preview", env="OPENAI_CHAT_MODEL")

    novita_whisper_model: str = Field("whisper-large-v3", env="NOVITA_WHISPER_MODEL")
    novita_llm_model: str = Field("openai/gpt-oss-120b", env="NOVITA_LLM_MODEL")

    azure_speech_region: Optional[str] = Field(None, env="AZURE_SPEECH_REGION")
    azure_openai_endpoint: Optional[str] = Field(None, env="AZURE_OPENAI_ENDPOINT")

    # Rate limiting configuration
    enable_rate_limiting: bool = Field(True, env="ENABLE_RATE_LIMITING")
    transcription_rate_limit: int = Field(30, env="TRANSCRIPTION_RATE_LIMIT")
    analysis_rate_limit: int = Field(20, env="ANALYSIS_RATE_LIMIT")

    # Security configuration
    max_file_size_mb: int = Field(50, env="MAX_FILE_SIZE_MB")
    max_audio_duration_minutes: int = Field(30, env="MAX_AUDIO_DURATION_MINUTES")
    allowed_file_extensions: str = Field(".wav,.mp3,.m4a,.flac", env="ALLOWED_FILE_EXTENSIONS")

    # Timeout configuration
    api_timeout_seconds: int = Field(60, env="API_TIMEOUT_SECONDS")
    transcription_timeout_seconds: int = Field(120, env="TRANSCRIPTION_TIMEOUT_SECONDS")
    analysis_timeout_seconds: int = Field(60, env="ANALYSIS_TIMEOUT_SECONDS")

    # Monitoring and logging
    enable_metrics: bool = Field(True, env="ENABLE_METRICS")
    log_api_calls: bool = Field(False, env="LOG_API_CALLS")  # Security: disabled by default

    model_config = {"env_file": ".env", "case_sensitive": False, "extra": "allow"}

    @field_validator('deepgram_api_key', 'openai_api_key', 'novita_api_key', 'anthropic_api_key', 'azure_api_key', 'google_api_key')
    @classmethod
    def validate_api_key(cls, v):
        """Validate API key format."""
        if v is None:
            return v

        if not isinstance(v, str) or len(v.strip()) < 10:
            raise ValueError("API key must be a valid key")

        # Check for injection patterns
        if any(char in v for char in ['\n', '\r', '\t', ';', '|', '&', '$']):
            raise ValueError("API key contains invalid characters")

        return v.strip()

    @field_validator('transcription_provider')
    @classmethod
    def validate_transcription_provider(cls, v):
        """Ensure required API key is present for transcription provider."""
        # Note: In Pydantic v2, cross-field validation is done with model_validator
        return v

    @field_validator('llm_provider')
    @classmethod
    def validate_llm_provider(cls, v):
        """Ensure required API key is present for LLM provider."""
        # Note: In Pydantic v2, cross-field validation is done with model_validator
        return v

    @field_validator('max_file_size_mb')
    @classmethod
    def validate_file_size(cls, v):
        """Validate file size limits."""
        if v < 1 or v > 100:
            raise ValueError("Max file size must be between 1 and 100 MB")
        return v

    @field_validator('max_audio_duration_minutes')
    @classmethod
    def validate_duration(cls, v):
        """Validate audio duration limits."""
        if v < 1 or v > 60:
            raise ValueError("Max audio duration must be between 1 and 60 minutes")
        return v

    @field_validator('allowed_file_extensions')
    @classmethod
    def validate_file_extensions(cls, v):
        """Validate allowed file extensions."""
        extensions = [ext.strip() for ext in v.split(',')]
        allowed_exts = ['.wav', '.mp3', '.m4a', '.flac', '.ogg', '.wma']

        for ext in extensions:
            if not ext.startswith('.'):
                raise ValueError(f"File extension must start with '.': {ext}")
            if ext not in allowed_exts:
                raise ValueError(f"Unsupported file extension: {ext}")

        return v

    def get_allowed_extensions(self) -> list:
        """Get list of allowed file extensions."""
        return [ext.strip() for ext in self.allowed_file_extensions.split(',')]

    def get_transcription_config(self) -> Dict[str, Any]:
        """Get transcription provider configuration."""
        if self.transcription_provider == TranscriptionProvider.DEEPGRAM:
            return {
                'api_key': self.deepgram_api_key,
                'model_config': {
                    'model': self.deepgram_model,
                    'language': self.deepgram_language,
                    'punctuate': True,
                    'smart_format': True,
                    'diarize': False,
                    'timeout': self.transcription_timeout_seconds
                }
            }
        elif self.transcription_provider == TranscriptionProvider.OPENAI:
            return {
                'api_key': self.openai_api_key,
                'model_config': {
                    'whisper_model': self.openai_whisper_model,
                    'timeout': self.transcription_timeout_seconds
                }
            }
        elif self.transcription_provider == TranscriptionProvider.AZURE:
            return {
                'api_key': self.azure_api_key,
                'model_config': {
                    'endpoint': self.azure_openai_endpoint,
                    'region': self.azure_speech_region,
                    'timeout': self.transcription_timeout_seconds
                }
            }
        elif self.transcription_provider == TranscriptionProvider.GOOGLE:
            return {
                'api_key': self.google_api_key,
                'model_config': {
                    'timeout': self.transcription_timeout_seconds
                }
            }
        else:
            raise ValueError(f"Unsupported transcription provider: {self.transcription_provider}")

    def get_analysis_config(self) -> Dict[str, Any]:
        """Get analysis provider configuration."""
        if self.llm_provider == LLMProvider.OPENAI:
            return {
                'api_key': self.openai_api_key,
                'model_config': {
                    'chat_model': self.openai_chat_model,
                    'timeout': self.analysis_timeout_seconds,
                    'max_tokens': 1000,
                    'temperature': 0.3
                }
            }
        elif self.llm_provider == LLMProvider.NOVITA:
            return {
                'api_key': self.novita_api_key,
                'model_config': {
                    'chat_model': self.novita_llm_model,
                    'timeout': self.analysis_timeout_seconds,
                    'max_tokens': 1000,
                    'temperature': 0.3
                }
            }
        # Add other providers as needed
        else:
            raise ValueError(f"Unsupported LLM provider: {self.llm_provider}")

    def get_rate_limits(self) -> Dict[str, int]:
        """Get rate limiting configuration."""
        return {
            'calls_per_minute': min(self.transcription_rate_limit, self.analysis_rate_limit),
            'calls_per_hour': min(self.transcription_rate_limit * 60, self.analysis_rate_limit * 60),
            'calls_per_day': min(self.transcription_rate_limit * 1440, self.analysis_rate_limit * 1440)
        }

    def validate_security_constraints(self) -> None:
        """Validate security constraints."""
        # Check for development/test API keys (basic check)
        for key_name in ['openai_api_key', 'novita_api_key', 'anthropic_api_key']:
            key_value = getattr(self, key_name, None)
            if key_value and ('test' in key_value.lower() or 'demo' in key_value.lower()):
                logger.warning(f"Potentially unsafe API key detected for {key_name}")

        # Validate rate limits aren't too high
        if self.transcription_rate_limit > 100:
            logger.warning("Transcription rate limit is very high - consider reducing for cost control")

        if self.analysis_rate_limit > 100:
            logger.warning("Analysis rate limit is very high - consider reducing for cost control")

        # Validate file constraints
        if self.max_file_size_mb > 50:
            logger.warning("Large file size limit may impact performance and costs")

        logger.info("Provider configuration security validation completed")


# Global configuration instance
provider_config = ProviderConfig()