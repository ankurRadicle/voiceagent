"""Deepgram provider implementation with security and rate limiting."""

import time
import asyncio
import logging
import json
from typing import List, Optional, Dict, Any
from pathlib import Path
import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from .base_provider import BaseProvider, TranscriptionResult, AnalysisResult
from .rate_limiter import global_rate_limiter, RateLimitExceeded

logger = logging.getLogger(__name__)


class DeepgramProvider(BaseProvider):
    """Deepgram provider for transcription and analysis."""

    def __init__(self, api_key: str, model_config: Optional[dict] = None):
        """Initialize Deepgram provider."""
        super().__init__(
            api_key=api_key,
            provider_name="deepgram",
            rate_limits={
                'calls_per_minute': 40,  # Conservative limits for cost control
                'calls_per_hour': 1000,
                'calls_per_day': 10000
            }
        )

        # Deepgram API configuration
        self.base_url = "https://api.deepgram.com/v1"
        self.headers = {
            "Authorization": f"Token {self.api_key}",
            "Content-Type": "application/json",
            "User-Agent": "VoiceAgent/1.0.0"
        }

        # Model configuration with security defaults for nova-3
        default_config = {
            'model': 'nova-3',
            'language': 'auto',  # Automatic language detection for multilingual support
            'punctuate': True,
            'diarize': False,
            'smart_format': True,
            'timeout': 45,
            'detect_language': True,  # Enable language detection
            'numerals': True,  # Convert numbers to numerals
            'profanity_filter': False  # Keep original content for analysis
        }
        self.model_config = {**default_config, **(model_config or {})}

        # HTTP client configuration
        self.client = httpx.AsyncClient(
            timeout=httpx.Timeout(self.model_config['timeout']),
            limits=httpx.Limits(max_connections=10, max_keepalive_connections=5)
        )

        logger.info("Deepgram provider initialized with security controls")

    async def __aenter__(self):
        """Async context manager entry."""
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.client.aclose()

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=10)
    )
    async def transcribe(self, audio_file_path: str) -> TranscriptionResult:
        """
        Transcribe audio using Deepgram.

        Args:
            audio_file_path: Path to audio file

        Returns:
            TranscriptionResult with validated data
        """
        start_time = time.time()

        try:
            # Security validation
            self._validate_audio_file(audio_file_path)

            # Rate limiting
            await global_rate_limiter.acquire(
                provider_name=f"{self.provider_name}_transcription",
                **self.rate_limits
            )

            logger.info(f"Starting Deepgram transcription for: {audio_file_path}")

            # Prepare request parameters for nova-3 model
            params = {
                'model': self.model_config['model'],
                'punctuate': self.model_config['punctuate'],
                'smart_format': self.model_config['smart_format'],
                'diarize': self.model_config['diarize'],
                'detect_language': self.model_config.get('detect_language', True),
                'numerals': self.model_config.get('numerals', True),
                'profanity_filter': self.model_config.get('profanity_filter', False)
            }

            # For multilingual support with nova-3, don't specify language parameter
            # or use specific language codes. Auto-detection is enabled via detect_language
            language_setting = self.model_config['language']
            if language_setting and language_setting != 'auto':
                params['language'] = language_setting
            # If language is 'auto' or None, omit the parameter for automatic detection

            # Read audio file
            with open(audio_file_path, 'rb') as audio_file:
                audio_data = audio_file.read()

            # Make transcription request
            response = await self.client.post(
                f"{self.base_url}/listen",
                params=params,
                content=audio_data,
                headers={
                    "Authorization": f"Token {self.api_key}",
                    "Content-Type": "audio/wav"  # Adjust based on file type
                }
            )

            # Handle HTTP errors
            if response.status_code == 429:
                raise RateLimitExceeded("Deepgram API rate limit exceeded")
            elif response.status_code >= 400:
                error_msg = f"Deepgram API error: {response.status_code} - {response.text}"
                logger.error(error_msg)
                raise Exception(error_msg)

            # Parse response
            result_data = response.json()

            # Extract transcription data from Deepgram response
            # Deepgram returns: {"results": {"channels": [{"alternatives": [{"transcript": "..."}]}]}}
            channels = result_data.get('results', {}).get('channels', [])
            if not channels:
                raise Exception("No transcription results returned from Deepgram")

            alternatives = channels[0].get('alternatives', [])
            if not alternatives:
                raise Exception("No transcription alternatives returned from Deepgram")

            # Get the best alternative
            best_alternative = alternatives[0]
            transcription_text = best_alternative.get('transcript', '')
            confidence = best_alternative.get('confidence', 0.0)

            # Extract additional metadata
            metadata = result_data.get('metadata', {})
            duration = metadata.get('duration')

            # Get detected language from response or use configured language
            detected_languages = metadata.get('detected_languages', [])
            if detected_languages and len(detected_languages) > 0:
                # Use the most confident detected language
                primary_language = detected_languages[0]
                language = primary_language.get('language', 'en')
                language_confidence = primary_language.get('confidence', 0.0)
                logger.info(f"Detected language: {language} (confidence: {language_confidence:.2f})")

                # Log all detected languages for multilingual content
                if len(detected_languages) > 1:
                    lang_info = [f"{lang.get('language', 'unknown')}({lang.get('confidence', 0):.2f})"
                                for lang in detected_languages]
                    logger.info(f"Multiple languages detected: {', '.join(lang_info)}")
            else:
                language = self.model_config['language'] if self.model_config['language'] != 'auto' else 'en'
                logger.info(f"Using configured language: {language}")

            # Extract words/segments if available
            segments = []
            words = best_alternative.get('words', [])
            if words:
                segments = [{
                    'start': word.get('start', 0),
                    'end': word.get('end', 0),
                    'text': word.get('word', ''),
                    'confidence': word.get('confidence', 0.0)
                } for word in words]

            # Create validated result with enhanced metadata
            result = TranscriptionResult(
                text=transcription_text,
                confidence=confidence,
                language=language,
                duration=duration,
                segments=segments,
                provider=self.provider_name
            )

            # Add multilingual metadata to the result if available
            if hasattr(result, 'metadata') or detected_languages:
                # Store detected languages in metadata for analysis
                multilingual_info = {
                    'detected_languages': detected_languages,
                    'primary_language': language,
                    'model_used': self.model_config['model'],
                    'language_detection_enabled': self.model_config.get('detect_language', True)
                }
                # Note: TranscriptionResult might need to be enhanced to store this metadata

            processing_time = time.time() - start_time
            logger.info(f"Deepgram transcription completed in {processing_time:.2f}s")

            return result

        except RateLimitExceeded:
            logger.error("Rate limit exceeded for Deepgram transcription")
            raise
        except httpx.TimeoutException:
            logger.error("Deepgram transcription timeout")
            raise Exception("Transcription timeout")
        except Exception as e:
            logger.error(f"Unexpected error in Deepgram transcription: {e}")
            raise Exception(f"Transcription failed: {e}")

    async def analyze_sentiment(self, text: str, questions: List[str]) -> AnalysisResult:
        """
        Deepgram doesn't provide sentiment analysis, so this is a basic implementation.
        For sentiment analysis, consider using a different provider or implementing
        a simple rule-based approach.

        Args:
            text: Transcribed text to analyze
            questions: Original survey questions

        Returns:
            AnalysisResult with basic analysis
        """
        start_time = time.time()

        try:
            # Security validation
            cleaned_text = self._validate_text_input(text)
            validated_questions = self._validate_questions(questions)

            logger.info("Starting basic sentiment analysis (Deepgram doesn't provide native sentiment analysis)")

            # Simple rule-based sentiment analysis
            positive_words = ['good', 'great', 'excellent', 'satisfied', 'happy', 'pleased', 'wonderful', 'amazing']
            negative_words = ['bad', 'terrible', 'awful', 'dissatisfied', 'unhappy', 'disappointed', 'horrible']

            text_lower = cleaned_text.lower()
            positive_count = sum(1 for word in positive_words if word in text_lower)
            negative_count = sum(1 for word in negative_words if word in text_lower)

            # Calculate satisfaction score (1-10 scale)
            if positive_count > negative_count:
                sentiment = "positive"
                satisfaction_score = min(10.0, 5.0 + (positive_count - negative_count) * 1.5)
                confidence = min(0.8, 0.3 + (positive_count / max(1, len(text_lower.split()))))
            elif negative_count > positive_count:
                sentiment = "negative"
                satisfaction_score = max(1.0, 5.0 - (negative_count - positive_count) * 1.5)
                confidence = min(0.8, 0.3 + (negative_count / max(1, len(text_lower.split()))))
            else:
                sentiment = "neutral"
                satisfaction_score = 5.0
                confidence = 0.3

            # Generate basic insights
            key_insights = []
            if positive_count > 0:
                key_insights.append(f"Found {positive_count} positive sentiment indicators")
            if negative_count > 0:
                key_insights.append(f"Found {negative_count} negative sentiment indicators")
            if not key_insights:
                key_insights.append("No clear sentiment indicators found")

            # Basic question response mapping
            question_responses = {}
            for i, question in enumerate(validated_questions):
                question_responses[str(i + 1)] = f"Response analysis for: {question[:50]}..."

            # Create result
            result = AnalysisResult(
                satisfaction_score=satisfaction_score,
                sentiment=sentiment,
                confidence=confidence,
                key_insights=key_insights,
                question_responses=question_responses,
                provider=f"{self.provider_name}_basic",
                processing_time=time.time() - start_time
            )

            logger.info(f"Basic sentiment analysis completed in {result.processing_time:.2f}s")
            return result

        except Exception as e:
            logger.error(f"Unexpected error in basic sentiment analysis: {e}")
            raise Exception(f"Analysis failed: {e}")

    async def health_check(self) -> Dict[str, Any]:
        """Check Deepgram API health."""
        try:
            # Test API connectivity with a simple request
            response = await self.client.get(
                f"{self.base_url}/projects",
                headers=self.headers
            )

            if response.status_code == 200:
                return {
                    "provider": self.provider_name,
                    "status": "healthy",
                    "models": {
                        "transcription": self.model_config['model'],
                        "language": self.model_config['language']
                    },
                    "rate_limits": self.rate_limits
                }
            else:
                raise Exception(f"API returned status {response.status_code}")

        except Exception as e:
            logger.error(f"Deepgram health check failed: {e}")
            return {
                "provider": self.provider_name,
                "status": "unhealthy",
                "error": str(e)
            }