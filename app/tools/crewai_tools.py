"""CrewAI-compatible tools for secure file and API operations."""

import os
import logging
import json
import asyncio
from pathlib import Path
from typing import Dict, Any, Optional, List
from crewai.tools import tool

logger = logging.getLogger(__name__)


def _run_transcription_sync(api_tools, audio_file_path):
    """Helper function to run transcription synchronously."""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    try:
        # Initialize providers if needed
        loop.run_until_complete(api_tools._initialize_providers())

        # Perform transcription
        result = loop.run_until_complete(
            api_tools._transcription_provider.transcribe(audio_file_path)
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


def _run_analysis_sync(api_tools, transcription_text, questions):
    """Helper function to run analysis synchronously."""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    try:
        # Initialize providers if needed
        loop.run_until_complete(api_tools._initialize_providers())

        # Perform analysis
        result = loop.run_until_complete(
            api_tools._analysis_provider.analyze_sentiment(transcription_text, questions)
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


def _run_health_check_sync(api_tools):
    """Helper function to run health check synchronously."""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    try:
        # Initialize providers if needed
        loop.run_until_complete(api_tools._initialize_providers())

        # Check transcription provider health
        transcription_health = loop.run_until_complete(
            api_tools._transcription_provider.health_check()
        )

        # Check analysis provider health
        analysis_health = loop.run_until_complete(
            api_tools._analysis_provider.health_check()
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


@tool("read_recording_file")
def read_recording_file(customer_id: str, question_index: Optional[int] = None) -> Dict[str, Any]:
    """
    Read audio recording file for transcription.

    Args:
        customer_id: Customer identifier
        question_index: Optional specific question index

    Returns:
        Dict containing file information and path
    """
    try:
        # Validate customer_id format
        if not customer_id or not customer_id.replace('-', '').replace('_', '').isalnum():
            raise ValueError("Invalid customer_id format")

        # Build recording directory path - recordings are stored directly in recordings folder
        base_path = Path("/var/projects/radicle/voiceagent/data")
        recordings_dir = base_path / "recordings"

        if not recordings_dir.exists():
            return {"error": f"Recordings directory not found", "exists": False}

        # Find recording files with pattern: {customer_id}_q{question_index}_*.ext
        recording_files = []
        for ext in ['.wav', '.mp3', '.m4a', '.flac']:
            if question_index is None:
                # Look for any files for this customer
                pattern = f"{customer_id}_q*{ext}"
            else:
                # Look for specific question index
                pattern = f"{customer_id}_q{question_index}_*{ext}"
            recording_files.extend(recordings_dir.glob(pattern))

        if not recording_files:
            return {"error": f"No recording files found for customer {customer_id}", "exists": False}

        # Return most recent file if multiple found
        latest_file = max(recording_files, key=lambda x: x.stat().st_mtime)

        # Security check: validate file size
        file_size = latest_file.stat().st_size
        max_file_size = 100 * 1024 * 1024  # 100MB limit
        if file_size > max_file_size:
            raise ValueError(f"File too large: {file_size} bytes")

        logger.info(f"Recording file located: {latest_file}")

        return {
            "file_path": str(latest_file),
            "file_size": file_size,
            "customer_id": customer_id,
            "question_index": question_index,
            "exists": True
        }

    except Exception as e:
        logger.error(f"Error reading recording file: {e}")
        return {"error": str(e), "exists": False}


@tool("read_customer_data")
def read_customer_data(customer_id: str) -> Dict[str, Any]:
    """
    Read customer data and questions.

    Args:
        customer_id: Customer identifier

    Returns:
        Dict containing customer information and questions
    """
    try:
        # Validate customer_id
        if not customer_id or not customer_id.replace('-', '').replace('_', '').isalnum():
            raise ValueError("Invalid customer_id format")

        # Read customers.json file
        base_path = Path("/var/projects/radicle/voiceagent/data")
        customers_file = base_path / "customers.json"

        if not customers_file.exists():
            return {"error": "Customers file not found"}

        with open(customers_file, 'r', encoding='utf-8') as f:
            customers_data = json.load(f)

        # Find customer
        customer = None
        if isinstance(customers_data, list):
            customer = next((c for c in customers_data if c.get('id') == customer_id), None)
        elif isinstance(customers_data, dict):
            customer = customers_data.get(customer_id)

        if not customer:
            return {"error": f"Customer {customer_id} not found"}

        # Return sanitized customer data
        return {
            "customer_id": customer_id,
            "name": customer.get("name", "Unknown"),
            "questions": customer.get("questions", []),
            "language": customer.get("language", "en"),
            "metadata": customer.get("metadata", {})
        }

    except Exception as e:
        logger.error(f"Error reading customer data: {e}")
        return {"error": str(e)}


@tool("save_transcription")
def save_transcription(customer_id: str, call_sid: str, transcription_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Save transcription results securely.

    Args:
        customer_id: Customer identifier
        call_sid: Call SID for tracking
        transcription_data: Transcription result data

    Returns:
        Dict indicating success or failure
    """
    try:
        # Validate inputs
        if not customer_id or not customer_id.replace('-', '').replace('_', '').isalnum():
            raise ValueError("Invalid customer_id format")

        if not call_sid or not call_sid.replace('-', '').replace('_', '').isalnum():
            raise ValueError("Invalid call_sid format")

        # Validate transcription data structure
        required_fields = ['text', 'confidence', 'provider', 'timestamp']
        for field in required_fields:
            if field not in transcription_data:
                raise ValueError(f"Missing required field: {field}")

        # Create transcriptions directory
        base_path = Path("/var/projects/radicle/voiceagent/data")
        transcriptions_dir = base_path / "transcriptions"
        transcriptions_dir.mkdir(exist_ok=True)

        # Create customer-specific subdirectory
        customer_dir = transcriptions_dir / customer_id
        customer_dir.mkdir(exist_ok=True)

        # Save transcription file
        transcription_file = customer_dir / f"{call_sid}.json"

        # Sanitize transcription data before saving
        sanitized_data = {
            "call_sid": call_sid,
            "customer_id": customer_id,
            "text": str(transcription_data.get('text', ''))[:50000],  # Limit size
            "confidence": float(transcription_data.get('confidence', 0.0)),
            "language": str(transcription_data.get('language', 'en')),
            "duration": transcription_data.get('duration'),
            "provider": str(transcription_data.get('provider', 'unknown')),
            "timestamp": transcription_data.get('timestamp'),
            "segments": transcription_data.get('segments', [])[:100]  # Limit segments
        }

        with open(transcription_file, 'w', encoding='utf-8') as f:
            json.dump(sanitized_data, f, indent=2, default=str)

        logger.info(f"Transcription saved: {transcription_file}")

        return {
            "success": True,
            "file_path": str(transcription_file),
            "call_sid": call_sid,
            "customer_id": customer_id
        }

    except Exception as e:
        logger.error(f"Error saving transcription: {e}")
        return {"success": False, "error": str(e)}


@tool("save_analysis")
def save_analysis(customer_id: str, call_sid: str, analysis_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Save satisfaction analysis results securely.

    Args:
        customer_id: Customer identifier
        call_sid: Call SID for tracking
        analysis_data: Analysis result data

    Returns:
        Dict indicating success or failure
    """
    try:
        # Validate inputs
        if not customer_id or not customer_id.replace('-', '').replace('_', '').isalnum():
            raise ValueError("Invalid customer_id format")

        if not call_sid or not call_sid.replace('-', '').replace('_', '').isalnum():
            raise ValueError("Invalid call_sid format")

        # Validate analysis data structure
        required_fields = ['satisfaction_score', 'sentiment', 'confidence', 'provider']
        for field in required_fields:
            if field not in analysis_data:
                raise ValueError(f"Missing required field: {field}")

        # Create analysis directory
        base_path = Path("/var/projects/radicle/voiceagent/data")
        analysis_dir = base_path / "analysis"
        analysis_dir.mkdir(exist_ok=True)

        # Create customer-specific subdirectory
        customer_dir = analysis_dir / customer_id
        customer_dir.mkdir(exist_ok=True)

        # Save analysis file
        analysis_file = customer_dir / f"{call_sid}.json"

        # Sanitize analysis data before saving
        sanitized_data = {
            "call_sid": call_sid,
            "customer_id": customer_id,
            "satisfaction_score": float(analysis_data.get('satisfaction_score', 5.0)),
            "sentiment": str(analysis_data.get('sentiment', 'neutral')),
            "confidence": float(analysis_data.get('confidence', 0.0)),
            "key_insights": analysis_data.get('key_insights', [])[:10],  # Limit insights
            "question_responses": analysis_data.get('question_responses', {}),
            "provider": str(analysis_data.get('provider', 'unknown')),
            "timestamp": analysis_data.get('timestamp'),
            "processing_time": analysis_data.get('processing_time')
        }

        with open(analysis_file, 'w', encoding='utf-8') as f:
            json.dump(sanitized_data, f, indent=2, default=str)

        logger.info(f"Analysis saved: {analysis_file}")

        return {
            "success": True,
            "file_path": str(analysis_file),
            "call_sid": call_sid,
            "customer_id": customer_id,
            "satisfaction_score": sanitized_data["satisfaction_score"]
        }

    except Exception as e:
        logger.error(f"Error saving analysis: {e}")
        return {"success": False, "error": str(e)}


@tool("transcribe_audio")
def transcribe_audio(audio_file_path: str) -> Dict[str, Any]:
    """
    Transcribe audio file using configured provider.

    Args:
        audio_file_path: Path to audio file

    Returns:
        Dict containing transcription results or error
    """
    try:
        # Import API tools to use the existing provider infrastructure
        from app.tools.api_tools import SecureAPITools

        # Create instance and run transcription
        api_tools = SecureAPITools()

        # Check if we're in an async context
        try:
            # Try to get the current event loop
            current_loop = asyncio.get_running_loop()
            # If we're in an async context, run in a thread
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(_run_transcription_sync, api_tools, audio_file_path)
                result = future.result()
        except RuntimeError:
            # No event loop running, we can create our own
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                result = _run_transcription_sync(api_tools, audio_file_path)
            finally:
                loop.close()

        return result

    except Exception as e:
        logger.error(f"Transcription failed: {e}")
        return {
            "success": False,
            "error": "Transcription failed",
            "error_type": "transcription_error",
            "message": str(e)
        }


@tool("analyze_satisfaction")
def analyze_satisfaction(transcription_text: str, questions: list) -> Dict[str, Any]:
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

        # Import API tools to use the existing provider infrastructure
        from app.tools.api_tools import SecureAPITools

        # Create instance and run analysis
        api_tools = SecureAPITools()

        # Check if we're in an async context
        try:
            # Try to get the current event loop
            current_loop = asyncio.get_running_loop()
            # If we're in an async context, run in a thread
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(_run_analysis_sync, api_tools, transcription_text, questions)
                result = future.result()
        except RuntimeError:
            # No event loop running, we can create our own
            result = _run_analysis_sync(api_tools, transcription_text, questions)

        return result

    except Exception as e:
        logger.error(f"Analysis failed: {e}")
        return {
            "success": False,
            "error": "Analysis failed",
            "error_type": "analysis_error",
            "message": str(e)
        }


@tool("check_provider_health")
def check_provider_health() -> Dict[str, Any]:
    """
    Check health of configured providers.

    Returns:
        Dict containing provider health status
    """
    try:
        # Import API tools to check provider health
        from app.tools.api_tools import SecureAPITools

        # Create instance and run health check
        api_tools = SecureAPITools()

        # Check if we're in an async context
        try:
            # Try to get the current event loop
            current_loop = asyncio.get_running_loop()
            # If we're in an async context, run in a thread
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(_run_health_check_sync, api_tools)
                result = future.result()
        except RuntimeError:
            # No event loop running, we can create our own
            result = _run_health_check_sync(api_tools)

        return result

    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return {
            "success": False,
            "error": "Health check failed",
            "message": str(e),
            "overall_status": "unhealthy"
        }