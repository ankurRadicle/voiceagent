"""Secure file tools for CrewAI agents with restricted access."""

import os
import logging
import json
from pathlib import Path
from typing import Dict, Any, Optional, List
# from crewai_tools import BaseTool  # Not available in current version
from crewai.tools import tool
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class SecureFileTools:
    """Secure file operations with restricted access."""

    def __init__(self, allowed_base_path: str = "/var/projects/radicle/voiceagent/data"):
        """
        Initialize secure file tools.

        Args:
            allowed_base_path: Base path for file operations (security boundary)
        """
        self.allowed_base_path = Path(allowed_base_path).resolve()
        self.max_file_size = 100 * 1024 * 1024  # 100MB limit
        logger.info(f"SecureFileTools initialized with base path: {self.allowed_base_path}")

    def _validate_path(self, file_path: str) -> Path:
        """
        Validate file path is within allowed boundaries.

        Args:
            file_path: Path to validate

        Returns:
            Resolved Path object

        Raises:
            ValueError: If path is outside allowed boundaries
        """
        try:
            path = Path(file_path).resolve()

            # Ensure path is within allowed base path
            if not str(path).startswith(str(self.allowed_base_path)):
                raise ValueError(f"Access denied: Path outside allowed directory: {file_path}")

            return path

        except Exception as e:
            logger.error(f"Path validation failed: {e}")
            raise ValueError(f"Invalid path: {file_path}")

    @tool("read_recording_file")
    def read_recording_file(self, customer_id: str, question_index: Optional[int] = None) -> Dict[str, Any]:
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

            # Build recording directory path
            recordings_dir = self.allowed_base_path / "recordings" / customer_id
            recordings_path = self._validate_path(str(recordings_dir))

            if not recordings_path.exists():
                return {"error": f"No recordings found for customer {customer_id}"}

            # Find recording files
            recording_files = []
            for ext in ['.wav', '.mp3', '.m4a', '.flac']:
                pattern = f"*{ext}" if question_index is None else f"*_q{question_index}_*{ext}"
                recording_files.extend(recordings_path.glob(pattern))

            if not recording_files:
                return {"error": f"No recording files found for customer {customer_id}"}

            # Return most recent file if multiple found
            latest_file = max(recording_files, key=lambda x: x.stat().st_mtime)

            # Security check: validate file size
            file_size = latest_file.stat().st_size
            if file_size > self.max_file_size:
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
    def read_customer_data(self, customer_id: str) -> Dict[str, Any]:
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
            customers_file = self.allowed_base_path / "customers.json"
            customers_path = self._validate_path(str(customers_file))

            if not customers_path.exists():
                return {"error": "Customers file not found"}

            with open(customers_path, 'r', encoding='utf-8') as f:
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
    def save_transcription(self, customer_id: str, call_sid: str, transcription_data: Dict[str, Any]) -> Dict[str, Any]:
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
            transcriptions_dir = self.allowed_base_path / "transcriptions"
            transcriptions_path = self._validate_path(str(transcriptions_dir))
            transcriptions_path.mkdir(exist_ok=True)

            # Create customer-specific subdirectory
            customer_dir = transcriptions_path / customer_id
            customer_path = self._validate_path(str(customer_dir))
            customer_path.mkdir(exist_ok=True)

            # Save transcription file
            transcription_file = customer_path / f"{call_sid}.json"
            transcription_path = self._validate_path(str(transcription_file))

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

            with open(transcription_path, 'w', encoding='utf-8') as f:
                json.dump(sanitized_data, f, indent=2, default=str)

            logger.info(f"Transcription saved: {transcription_path}")

            return {
                "success": True,
                "file_path": str(transcription_path),
                "call_sid": call_sid,
                "customer_id": customer_id
            }

        except Exception as e:
            logger.error(f"Error saving transcription: {e}")
            return {"success": False, "error": str(e)}

    @tool("save_analysis")
    def save_analysis(self, customer_id: str, call_sid: str, analysis_data: Dict[str, Any]) -> Dict[str, Any]:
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
            analysis_dir = self.allowed_base_path / "analysis"
            analysis_path = self._validate_path(str(analysis_dir))
            analysis_path.mkdir(exist_ok=True)

            # Create customer-specific subdirectory
            customer_dir = analysis_path / customer_id
            customer_path = self._validate_path(str(customer_dir))
            customer_path.mkdir(exist_ok=True)

            # Save analysis file
            analysis_file = customer_path / f"{call_sid}.json"
            analysis_file_path = self._validate_path(str(analysis_file))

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

            with open(analysis_file_path, 'w', encoding='utf-8') as f:
                json.dump(sanitized_data, f, indent=2, default=str)

            logger.info(f"Analysis saved: {analysis_file_path}")

            return {
                "success": True,
                "file_path": str(analysis_file_path),
                "call_sid": call_sid,
                "customer_id": customer_id,
                "satisfaction_score": sanitized_data["satisfaction_score"]
            }

        except Exception as e:
            logger.error(f"Error saving analysis: {e}")
            return {"success": False, "error": str(e)}


# Global secure file tools instance
secure_file_tools = SecureFileTools()