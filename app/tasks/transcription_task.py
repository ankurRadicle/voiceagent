"""Transcription task with comprehensive error handling and security controls."""

import logging
from typing import Dict, Any, Optional
from crewai import Task

logger = logging.getLogger(__name__)


class TranscriptionTask:
    """CrewAI task for audio transcription with security and error handling."""

    def __init__(self):
        """Initialize transcription task."""
        self.name = "TranscriptionTask"
        logger.info("TranscriptionTask initialized with security controls")

    def create_task(self,
                    agent,
                    customer_id: str,
                    call_sid: str,
                    context: Optional[Dict[str, Any]] = None) -> Task:
        """
        Create a CrewAI task for transcription.

        Args:
            agent: The agent to execute this task
            customer_id: Customer identifier
            call_sid: Call SID for tracking
            context: Optional context data

        Returns:
            CrewAI Task object
        """
        try:
            # Validate inputs
            if not customer_id or not isinstance(customer_id, str):
                raise ValueError("Invalid customer_id provided")

            if not call_sid or not isinstance(call_sid, str):
                raise ValueError("Invalid call_sid provided")

            # Create task description with security constraints
            task_description = self._create_task_description(customer_id, call_sid, context)

            # Create the task
            task = Task(
                description=task_description,
                agent=agent,
                expected_output=self._get_expected_output(),
                tools=agent.tools,
                async_execution=False,  # Synchronous for better error handling
                callback=self._task_callback
            )

            logger.info(f"Transcription task created for customer: {customer_id}, call: {call_sid}")
            return task

        except Exception as e:
            logger.error(f"Error creating transcription task: {e}")
            raise

    def _create_task_description(self,
                                customer_id: str,
                                call_sid: str,
                                context: Optional[Dict[str, Any]] = None) -> str:
        """
        Create detailed task description with security instructions.

        Args:
            customer_id: Customer identifier
            call_sid: Call SID
            context: Optional context data

        Returns:
            Task description string
        """
        context_info = ""
        if context:
            context_info = f"\\nAdditional context: {context}"

        return f"""
        TRANSCRIPTION TASK: Convert audio recording to text for customer {customer_id} and call {call_sid}

        SECURITY REQUIREMENTS (MANDATORY):
        - Only access files within the designated data directory structure
        - Validate all file paths before processing
        - Use only the provided secure tools for file and API operations
        - Do not modify or delete existing files
        - Handle all errors gracefully and report them clearly
        - Respect API rate limits and timeout constraints
        - Log all actions for security monitoring

        EXECUTION STEPS:
        1. Use the read_recording_file tool to locate the audio recording for customer_id: {customer_id}
           - Validate that the file exists and is accessible
           - Check file format and size constraints

        2. If recording file is found, use the transcribe_audio tool to convert audio to text
           - Handle API rate limiting gracefully
           - Validate transcription quality and confidence scores
           - Report any errors or warnings

        3. Use the save_transcription tool to store the results with call_sid: {call_sid}
           - Ensure data is saved in the correct location
           - Validate that the save operation was successful

        4. Provide a comprehensive summary of the transcription process including:
           - Success/failure status
           - Transcription text (if successful)
           - Confidence score and language detection
           - Any errors or warnings encountered
           - File paths used
           - Processing metrics

        ERROR HANDLING:
        - If any step fails, stop processing and report the specific error
        - Include the step name where the error occurred
        - Provide actionable error messages
        - Do not attempt to bypass security constraints

        VALIDATION REQUIREMENTS:
        - Verify transcription text is not empty
        - Check confidence score is reasonable (> 0.1)
        - Validate file paths are within allowed boundaries
        - Confirm all required tools are available and working{context_info}

        Remember: Security and data integrity are paramount. Do not compromise on validation or error handling.
        """

    def _get_expected_output(self) -> str:
        """Get expected output format for the task."""
        return """
        A comprehensive transcription report containing:

        1. EXECUTION STATUS:
           - Overall success/failure status
           - Completed steps list
           - Any errors or warnings

        2. TRANSCRIPTION RESULTS (if successful):
           - Full transcription text
           - Confidence score (0.0 to 1.0)
           - Detected language
           - Audio duration (if available)
           - Provider used

        3. FILE INFORMATION:
           - Source audio file path
           - Transcription output file path
           - File sizes and validation status

        4. PROCESSING METRICS:
           - Processing time
           - API calls made
           - Rate limiting encountered (if any)

        5. SECURITY VALIDATION:
           - Confirmation that all security constraints were followed
           - File path validation results
           - Tool usage summary

        The output must be in a structured format that can be easily parsed and validated.
        """

    def _task_callback(self, task_output: Any) -> None:
        """
        Callback function for task completion monitoring.

        Args:
            task_output: Output from the completed task
        """
        try:
            logger.info(f"Transcription task callback triggered")

            # Log task completion
            if hasattr(task_output, 'raw_output'):
                output_summary = str(task_output.raw_output)[:500]  # First 500 chars
                logger.info(f"Task output summary: {output_summary}")

            # Check for security violations or errors
            if isinstance(task_output, dict):
                if task_output.get('security_violation'):
                    logger.error("Security violation detected in transcription task")

                if not task_output.get('success', False):
                    logger.warning(f"Transcription task failed: {task_output.get('error', 'Unknown error')}")
                else:
                    logger.info("Transcription task completed successfully")

        except Exception as e:
            logger.error(f"Error in transcription task callback: {e}")

    def validate_output(self, task_output: Any) -> Dict[str, Any]:
        """
        Validate task output for completeness and security.

        Args:
            task_output: Output from the task

        Returns:
            Dict containing validation results
        """
        try:
            # Basic structure validation
            if not isinstance(task_output, dict):
                return {
                    "valid": False,
                    "error": "Task output must be a dictionary"
                }

            # Check required fields
            required_fields = ['success', 'customer_id', 'call_sid']
            for field in required_fields:
                if field not in task_output:
                    return {
                        "valid": False,
                        "error": f"Missing required field: {field}"
                    }

            # Validate success case
            if task_output.get('success', False):
                if 'transcription' not in task_output:
                    return {
                        "valid": False,
                        "error": "Missing transcription data in successful result"
                    }

                transcription = task_output['transcription']
                if not transcription.get('text'):
                    return {
                        "valid": False,
                        "error": "Empty transcription text"
                    }

                confidence = transcription.get('confidence', 0.0)
                if not isinstance(confidence, (int, float)) or confidence < 0 or confidence > 1:
                    return {
                        "valid": False,
                        "error": "Invalid confidence score"
                    }

            # Security validation
            security_checks = [
                self._validate_no_path_traversal(task_output),
                self._validate_no_sensitive_data_exposure(task_output)
            ]

            for check in security_checks:
                if not check['valid']:
                    return check

            logger.info("Task output validation passed")
            return {"valid": True}

        except Exception as e:
            logger.error(f"Error validating task output: {e}")
            return {
                "valid": False,
                "error": str(e)
            }

    def _validate_no_path_traversal(self, task_output: Dict[str, Any]) -> Dict[str, Any]:
        """Validate no path traversal attempts in file paths."""
        try:
            file_path = task_output.get('file_path', '')
            if file_path and ('..' in file_path or file_path.startswith('/')):
                if not file_path.startswith('/var/projects/radicle/voiceagent/data/'):
                    return {
                        "valid": False,
                        "error": "Potential path traversal detected"
                    }
            return {"valid": True}
        except:
            return {"valid": False, "error": "Path validation error"}

    def _validate_no_sensitive_data_exposure(self, task_output: Dict[str, Any]) -> Dict[str, Any]:
        """Validate no sensitive data exposure."""
        try:
            # Convert output to string for pattern checking
            output_str = str(task_output).lower()

            # Check for potential API keys or tokens
            sensitive_patterns = ['api_key', 'token', 'password', 'secret']
            for pattern in sensitive_patterns:
                if pattern in output_str:
                    logger.warning(f"Potential sensitive data pattern detected: {pattern}")
                    # Don't fail validation but log for monitoring

            return {"valid": True}
        except:
            return {"valid": False, "error": "Sensitive data validation error"}