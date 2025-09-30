"""Secure API tools for CrewAI agents with rate limiting and validation."""

import logging
import asyncio
from typing import Dict, Any, List, Optional
from crewai.tools import tool

from app.providers.openai_provider import OpenAIProvider
from app.providers.deepgram_provider import DeepgramProvider
from app.providers.rate_limiter import RateLimitExceeded
from app.config.provider_config import provider_config

logger = logging.getLogger(__name__)


class SecureAPITools:
    """Secure API tools with provider abstraction and rate limiting."""

    def __init__(self):
        """Initialize secure API tools."""
        self._transcription_provider = None
        self._analysis_provider = None
        self._initialized = False

    async def _initialize_providers(self):
        """Initialize providers based on configuration."""
        if self._initialized:
            return

        try:
            # Initialize transcription provider
            transcription_config = provider_config.get_transcription_config()
            if provider_config.transcription_provider.value == "deepgram":
                self._transcription_provider = DeepgramProvider(
                    api_key=transcription_config['api_key'],
                    model_config=transcription_config['model_config']
                )
            elif provider_config.transcription_provider.value == "openai":
                self._transcription_provider = OpenAIProvider(
                    api_key=transcription_config['api_key'],
                    model_config=transcription_config['model_config']
                )
            else:
                raise ValueError(f"Unsupported transcription provider: {provider_config.transcription_provider}. Supported providers: deepgram, openai")

            # Initialize analysis provider
            analysis_config = provider_config.get_analysis_config()
            if provider_config.llm_provider.value == "openai":
                self._analysis_provider = OpenAIProvider(
                    api_key=analysis_config['api_key'],
                    model_config=analysis_config['model_config']
                )
            elif provider_config.llm_provider.value == "novita":
                # Import only if needed for analysis
                from app.providers.novita_provider import NovitaProvider
                self._analysis_provider = NovitaProvider(
                    api_key=analysis_config['api_key'],
                    model_config=analysis_config['model_config']
                )
            else:
                raise ValueError(f"Unsupported analysis provider: {provider_config.llm_provider}")

            self._initialized = True
            logger.info("SecureAPITools initialized successfully")

        except Exception as e:
            logger.error(f"Failed to initialize providers: {e}")
            raise

    @tool("transcribe_audio")
    def transcribe_audio(self, audio_file_path: str) -> Dict[str, Any]:
        """
        Transcribe audio file using configured provider.

        Args:
            audio_file_path: Path to audio file

        Returns:
            Dict containing transcription results or error
        """
        try:
            # Run async initialization and transcription in sync context
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

            try:
                # Initialize providers if needed
                loop.run_until_complete(self._initialize_providers())

                # Perform transcription
                result = loop.run_until_complete(
                    self._transcription_provider.transcribe(audio_file_path)
                )

                logger.info(f"Transcription completed for: {audio_file_path}")

                return {
                    "success": True,
                    "text": result.text,
                    "confidence": result.confidence,
                    "language": result.language,
                    "duration": result.duration,
                    "provider": result.provider,
                    "timestamp": result.timestamp.isoformat() if result.timestamp else None,
                    "segments": result.segments
                }

            finally:
                loop.close()

        except RateLimitExceeded as e:
            logger.error(f"Rate limit exceeded for transcription: {e}")
            return {
                "success": False,
                "error": "Rate limit exceeded",
                "error_type": "rate_limit",
                "message": str(e)
            }
        except Exception as e:
            logger.error(f"Transcription failed: {e}")
            return {
                "success": False,
                "error": "Transcription failed",
                "error_type": "transcription_error",
                "message": str(e)
            }

    @tool("analyze_satisfaction")
    def analyze_satisfaction(self, transcription_text: str, questions: List[str]) -> Dict[str, Any]:
        """
        Analyze customer satisfaction from transcription.

        Args:
            transcription_text: Transcribed customer responses
            questions: List of survey questions

        Returns:
            Dict containing analysis results or error
        """
        try:
            # Validate inputs
            if not transcription_text or not transcription_text.strip():
                return {
                    "success": False,
                    "error": "Empty transcription text",
                    "error_type": "validation_error"
                }

            if not questions or len(questions) == 0:
                return {
                    "success": False,
                    "error": "No questions provided",
                    "error_type": "validation_error"
                }

            # Run async initialization and analysis in sync context
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

            try:
                # Initialize providers if needed
                loop.run_until_complete(self._initialize_providers())

                # Perform analysis
                result = loop.run_until_complete(
                    self._analysis_provider.analyze_sentiment(transcription_text, questions)
                )

                logger.info("Satisfaction analysis completed")

                return {
                    "success": True,
                    "satisfaction_score": result.satisfaction_score,
                    "sentiment": result.sentiment,
                    "confidence": result.confidence,
                    "key_insights": result.key_insights,
                    "question_responses": result.question_responses,
                    "provider": result.provider,
                    "timestamp": result.timestamp.isoformat() if result.timestamp else None,
                    "processing_time": result.processing_time
                }

            finally:
                loop.close()

        except RateLimitExceeded as e:
            logger.error(f"Rate limit exceeded for analysis: {e}")
            return {
                "success": False,
                "error": "Rate limit exceeded",
                "error_type": "rate_limit",
                "message": str(e)
            }
        except Exception as e:
            logger.error(f"Analysis failed: {e}")
            return {
                "success": False,
                "error": "Analysis failed",
                "error_type": "analysis_error",
                "message": str(e)
            }

    @tool("check_provider_health")
    def check_provider_health(self) -> Dict[str, Any]:
        """
        Check health of configured providers.

        Returns:
            Dict containing provider health status
        """
        try:
            # Run health check in sync context
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

            try:
                # Initialize providers if needed
                loop.run_until_complete(self._initialize_providers())

                # Check transcription provider health
                transcription_health = loop.run_until_complete(
                    self._transcription_provider.health_check()
                )

                # Check analysis provider health
                analysis_health = loop.run_until_complete(
                    self._analysis_provider.health_check()
                )

                return {
                    "success": True,
                    "transcription_provider": transcription_health,
                    "analysis_provider": analysis_health,
                    "overall_status": "healthy" if (
                        transcription_health.get("status") == "healthy" and
                        analysis_health.get("status") == "healthy"
                    ) else "unhealthy"
                }

            finally:
                loop.close()

        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return {
                "success": False,
                "error": "Health check failed",
                "message": str(e),
                "overall_status": "unhealthy"
            }

    def get_provider_info(self) -> Dict[str, Any]:
        """Get information about configured providers."""
        return {
            "transcription_provider": provider_config.transcription_provider.value,
            "analysis_provider": provider_config.llm_provider.value,
            "rate_limiting_enabled": provider_config.enable_rate_limiting,
            "max_file_size_mb": provider_config.max_file_size_mb,
            "allowed_extensions": provider_config.get_allowed_extensions(),
            "timeouts": {
                "transcription": provider_config.transcription_timeout_seconds,
                "analysis": provider_config.analysis_timeout_seconds
            }
        }


# Global secure API tools instance
secure_api_tools = SecureAPITools()