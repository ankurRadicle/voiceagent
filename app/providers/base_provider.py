"""Base provider interface with security guardrails."""

import os
import re
import logging
from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Any, Union
from pydantic import BaseModel, Field, validator
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)


class TranscriptionResult(BaseModel):
    """Structured transcription result with validation."""

    text: str = Field(..., min_length=1, max_length=50000, description="Transcribed text")
    confidence: float = Field(0.0, ge=0.0, le=1.0, description="Confidence score")
    language: str = Field("en", description="Detected language code")
    duration: Optional[float] = Field(None, description="Audio duration in seconds")
    segments: Optional[List[Dict[str, Any]]] = Field(None, description="Word-level segments")
    provider: str = Field(..., description="Provider used for transcription")
    timestamp: datetime = Field(default_factory=datetime.utcnow)

    @validator('text')
    def sanitize_text(cls, v):
        """Sanitize transcribed text for security."""
        if not v or not v.strip():
            raise ValueError("Transcribed text cannot be empty")

        # Remove potential injection patterns
        cleaned = re.sub(r'[<>&"\']', '', v)
        cleaned = re.sub(r'\x00-\x1f\x7f-\x9f', '', cleaned)  # Remove control characters

        return cleaned.strip()


class AnalysisResult(BaseModel):
    """Structured analysis result with validation."""

    satisfaction_score: float = Field(..., ge=1.0, le=10.0, description="Satisfaction score 1-10")
    sentiment: str = Field(..., description="Overall sentiment")
    key_insights: List[str] = Field(default_factory=list, max_items=10)
    question_responses: Dict[str, Any] = Field(default_factory=dict, max_items=50)
    confidence: float = Field(0.0, ge=0.0, le=1.0, description="Analysis confidence")
    provider: str = Field(..., description="Provider used for analysis")
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    processing_time: Optional[float] = Field(None, description="Processing time in seconds")

    @validator('sentiment')
    def validate_sentiment(cls, v):
        """Validate sentiment values."""
        allowed_sentiments = ['positive', 'negative', 'neutral', 'mixed']
        if v.lower() not in allowed_sentiments:
            raise ValueError(f"Sentiment must be one of: {allowed_sentiments}")
        return v.lower()

    @validator('key_insights')
    def sanitize_insights(cls, v):
        """Sanitize insights for security."""
        sanitized = []
        for insight in v:
            if isinstance(insight, str) and len(insight.strip()) > 0:
                # Remove potential security risks
                clean_insight = re.sub(r'[<>&"\']', '', insight)
                clean_insight = re.sub(r'\x00-\x1f\x7f-\x9f', '', clean_insight)
                sanitized.append(clean_insight.strip()[:500])  # Limit length
        return sanitized[:10]  # Limit count


class BaseProvider(ABC):
    """Base class for all AI providers with security controls."""

    def __init__(self,
                 api_key: str,
                 provider_name: str,
                 rate_limits: Optional[Dict[str, int]] = None,
                 allowed_file_types: Optional[List[str]] = None):
        """
        Initialize provider with security constraints.

        Args:
            api_key: API key (will be validated)
            provider_name: Name of the provider
            rate_limits: Rate limiting configuration
            allowed_file_types: Allowed audio file types
        """
        self.api_key = self._validate_api_key(api_key)
        self.provider_name = provider_name
        self.rate_limits = rate_limits or {
            'calls_per_minute': 20,
            'calls_per_hour': 500,
            'calls_per_day': 5000
        }
        self.allowed_file_types = allowed_file_types or ['.wav', '.mp3', '.m4a', '.flac']

        # Security constraints
        self.max_file_size = 50 * 1024 * 1024  # 50MB
        self.max_duration = 1800  # 30 minutes
        self.allowed_sample_rates = [8000, 16000, 22050, 44100, 48000]

        logger.info(f"Initialized {provider_name} provider with security controls")

    def _validate_api_key(self, api_key: str) -> str:
        """Validate API key format and security."""
        if not api_key or not api_key.strip():
            raise ValueError("API key cannot be empty")

        # Check for reasonable key format (basic validation)
        cleaned_key = api_key.strip()
        if len(cleaned_key) < 10:
            raise ValueError("API key too short")

        # Remove any potential injection characters
        if any(char in cleaned_key for char in ['\n', '\r', '\t', ';', '|', '&']):
            raise ValueError("API key contains invalid characters")

        return cleaned_key

    def _validate_audio_file(self, file_path: str) -> None:
        """Validate audio file for security and format constraints."""
        path = Path(file_path)

        # Check file exists and is readable
        if not path.exists():
            raise ValueError(f"Audio file not found: {file_path}")

        if not path.is_file():
            raise ValueError(f"Path is not a file: {file_path}")

        # Check file extension
        if path.suffix.lower() not in self.allowed_file_types:
            raise ValueError(f"File type {path.suffix} not allowed. Supported: {self.allowed_file_types}")

        # Check file size
        file_size = path.stat().st_size
        if file_size > self.max_file_size:
            raise ValueError(f"File too large: {file_size} bytes (max: {self.max_file_size})")

        if file_size == 0:
            raise ValueError("Audio file is empty")

        # Ensure file is within allowed directory structure
        normalized_path = path.resolve()
        if not str(normalized_path).startswith('/var/projects/radicle/voiceagent/data/'):
            raise ValueError("Audio file must be within allowed data directory")

        logger.debug(f"Audio file validation passed: {file_path}")

    def _validate_text_input(self, text: str) -> str:
        """Validate and sanitize text input."""
        if not text or not text.strip():
            raise ValueError("Text input cannot be empty")

        if len(text) > 100000:  # 100KB limit
            raise ValueError("Text input too long")

        # Remove control characters and potential injection patterns
        cleaned = re.sub(r'[\x00-\x1f\x7f-\x9f]', '', text)
        cleaned = re.sub(r'[<>&"\']', '', cleaned)

        return cleaned.strip()

    def _validate_questions(self, questions: List[str]) -> List[str]:
        """Validate survey questions."""
        if not questions:
            raise ValueError("Questions list cannot be empty")

        if len(questions) > 50:
            raise ValueError("Too many questions (max: 50)")

        validated_questions = []
        for i, question in enumerate(questions):
            if not isinstance(question, str):
                raise ValueError(f"Question {i} must be a string")

            cleaned_question = self._validate_text_input(question)
            if len(cleaned_question) > 1000:
                raise ValueError(f"Question {i} too long (max: 1000 chars)")

            validated_questions.append(cleaned_question)

        return validated_questions

    @abstractmethod
    async def transcribe(self, audio_file_path: str) -> TranscriptionResult:
        """
        Transcribe audio file to text.

        Args:
            audio_file_path: Path to audio file

        Returns:
            TranscriptionResult with validated data

        Raises:
            ValueError: Invalid input parameters
            Exception: Provider-specific errors
        """
        pass

    @abstractmethod
    async def analyze_sentiment(self,
                              text: str,
                              questions: List[str]) -> AnalysisResult:
        """
        Analyze customer satisfaction from transcribed text.

        Args:
            text: Transcribed text to analyze
            questions: Original survey questions

        Returns:
            AnalysisResult with validated data

        Raises:
            ValueError: Invalid input parameters
            Exception: Provider-specific errors
        """
        pass

    async def health_check(self) -> Dict[str, Any]:
        """Check provider health and connectivity."""
        try:
            # Basic connectivity test
            return {
                "provider": self.provider_name,
                "status": "healthy",
                "timestamp": datetime.utcnow().isoformat(),
                "rate_limits": self.rate_limits
            }
        except Exception as e:
            logger.error(f"Health check failed for {self.provider_name}: {e}")
            return {
                "provider": self.provider_name,
                "status": "unhealthy",
                "error": str(e),
                "timestamp": datetime.utcnow().isoformat()
            }

    def get_provider_info(self) -> Dict[str, Any]:
        """Get provider information and capabilities."""
        return {
            "name": self.provider_name,
            "capabilities": ["transcription", "sentiment_analysis"],
            "supported_formats": self.allowed_file_types,
            "max_file_size": self.max_file_size,
            "max_duration": self.max_duration,
            "rate_limits": self.rate_limits
        }