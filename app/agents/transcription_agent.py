"""Transcription agent with security controls and restricted permissions."""

import logging
from typing import Dict, Any, List
from crewai import Agent, LLM
from langchain_openai import ChatOpenAI
from langchain_anthropic import ChatAnthropic

from app.tools.crewai_tools import (
    read_recording_file,
    save_transcription,
    transcribe_audio,
    check_provider_health
)
from app.config.provider_config import provider_config

logger = logging.getLogger(__name__)


class TranscriptionAgent:
    """CrewAI agent for audio transcription with security restrictions."""

    def __init__(self):
        """Initialize transcription agent with security controls."""
        self.name = "TranscriptionAgent"
        self.llm = self._create_llm()
        self.agent = self._create_agent()
        logger.info("TranscriptionAgent initialized with security controls")

    def _create_llm(self) -> LLM:
        """Create LLM instance based on configuration."""
        try:
            llm_provider = provider_config.llm_provider.value

            if llm_provider == "openai":
                return LLM(
                    model="gpt-4-turbo-preview",
                    api_key=provider_config.openai_api_key,
                    temperature=0.3,
                    max_tokens=1000
                )
            elif llm_provider == "anthropic":
                return LLM(
                    model="claude-3-sonnet-20240229",
                    api_key=provider_config.anthropic_api_key,
                    temperature=0.3,
                    max_tokens=1000
                )
            elif llm_provider == "novita":
                # Novita.ai through OpenAI-compatible API (for analysis only, not transcription)
                return LLM(
                    model=f"novita/{provider_config.novita_llm_model}",
                    api_key=provider_config.novita_api_key,
                    base_url="https://api.novita.ai/v3/openai",
                    temperature=0.3,
                    max_tokens=1000
                )
            else:
                # Fallback to OpenAI if configured
                if provider_config.openai_api_key:
                    return LLM(
                        model="gpt-4-turbo-preview",
                        api_key=provider_config.openai_api_key,
                        temperature=0.3
                    )
                else:
                    raise ValueError(f"Unsupported LLM provider: {llm_provider}")

        except Exception as e:
            logger.error(f"Error creating LLM: {e}")
            raise

    def _create_agent(self) -> Agent:
        """Create the CrewAI agent with restricted tools and permissions."""

        # Define secure tools for this agent - use CrewAI-compatible tools
        agent_tools = [
            read_recording_file,
            save_transcription,
            transcribe_audio,
            check_provider_health
        ]

        # Create agent with security-focused configuration
        agent = Agent(
            role="Audio-to-Text Converter",
            goal="Convert call recordings to accurate text transcriptions securely",
            backstory="""You are an expert in speech recognition and audio processing,
            specialized in converting customer call recordings into accurate text transcriptions.

            SECURITY CONSTRAINTS:
            - You can only access audio files within the designated recordings directory
            - You must validate all file paths before processing
            - You cannot modify or delete existing files, only read and create new transcriptions
            - You must use only the provided secure tools for file and API operations
            - All transcriptions must be saved in the designated transcriptions directory
            - You cannot access files outside the approved data directory structure

            OPERATIONAL CONSTRAINTS:
            - Process only audio files with approved extensions (.wav, .mp3, .m4a, .flac)
            - Respect file size limits (max 50MB per file)
            - Handle rate limiting gracefully and report errors appropriately
            - Validate transcription quality and confidence scores

            Your primary responsibility is to safely and accurately transcribe customer
            call recordings while maintaining strict security boundaries.""",

            tools=agent_tools,
            llm=self.llm,  # Use configured LLM
            verbose=True,
            allow_delegation=False,  # Security: prevent delegation to other agents
            max_execution_time=300,  # 5-minute timeout for security
            step_callback=self._step_callback
        )

        return agent

    def _step_callback(self, step) -> None:
        """
        Security callback to monitor agent steps.

        Args:
            step: Step information from CrewAI
        """
        try:
            # Safely extract step information without assuming specific attributes
            step_info = "unknown"

            # Convert step to string for logging
            step_str = str(step)

            # Extract relevant information for security monitoring
            if 'tool' in step_str.lower():
                step_info = f"tool_execution: {step_str[:100]}"
            elif 'action' in step_str.lower():
                step_info = f"agent_action: {step_str[:100]}"
            else:
                step_info = f"agent_step: {step_str[:100]}"

            # Log all agent actions for security monitoring
            logger.info(f"TranscriptionAgent step: {step_info}")

            # Check for suspicious activities in the string representation
            if any(keyword in step_str.lower() for keyword in ['delete', 'remove', 'modify', 'execute']):
                logger.warning(f"Potentially unsafe action detected in step: {step_info}")

        except Exception as e:
            logger.error(f"Error in step callback: {e}")
            # Continue execution even if callback fails

    def get_capabilities(self) -> Dict[str, Any]:
        """Get agent capabilities and restrictions."""
        return {
            "name": self.name,
            "role": "Audio-to-Text Converter",
            "capabilities": [
                "Read audio recording files",
                "Transcribe audio using secure API providers",
                "Save transcription results",
                "Check provider health status"
            ],
            "restrictions": [
                "Cannot access files outside data directory",
                "Cannot modify or delete existing files",
                "Cannot delegate tasks to other agents",
                "Limited to approved audio file formats",
                "Subject to file size and timeout limits",
                "Must respect API rate limits"
            ],
            "supported_formats": [".wav", ".mp3", ".m4a", ".flac"],
            "max_file_size": "50MB",
            "timeout": "5 minutes"
        }

    def validate_input(self, customer_id: str, call_sid: str) -> Dict[str, Any]:
        """
        Validate input parameters before processing.

        Args:
            customer_id: Customer identifier
            call_sid: Call SID for tracking

        Returns:
            Dict containing validation results
        """
        try:
            # Validate customer_id format
            if not customer_id or not isinstance(customer_id, str):
                return {"valid": False, "error": "Invalid customer_id"}

            if not customer_id.replace('-', '').replace('_', '').isalnum():
                return {"valid": False, "error": "Customer_id contains invalid characters"}

            if len(customer_id) > 50:
                return {"valid": False, "error": "Customer_id too long"}

            # Validate call_sid format
            if not call_sid or not isinstance(call_sid, str):
                return {"valid": False, "error": "Invalid call_sid"}

            if not call_sid.replace('-', '').replace('_', '').isalnum():
                return {"valid": False, "error": "Call_sid contains invalid characters"}

            if len(call_sid) > 50:
                return {"valid": False, "error": "Call_sid too long"}

            logger.info(f"Input validation passed for customer_id: {customer_id}, call_sid: {call_sid}")
            return {"valid": True}

        except Exception as e:
            logger.error(f"Input validation error: {e}")
            return {"valid": False, "error": str(e)}

    def process_transcription(self, customer_id: str, call_sid: str) -> Dict[str, Any]:
        """
        Process audio transcription for a customer call.

        Args:
            customer_id: Customer identifier
            call_sid: Call SID for tracking

        Returns:
            Dict containing transcription results
        """
        try:
            # Validate inputs
            validation_result = self.validate_input(customer_id, call_sid)
            if not validation_result["valid"]:
                return {
                    "success": False,
                    "error": validation_result["error"],
                    "customer_id": customer_id,
                    "call_sid": call_sid
                }

            logger.info(f"Starting transcription process for customer: {customer_id}, call: {call_sid}")

            # Create execution context for the agent
            context = {
                "customer_id": customer_id,
                "call_sid": call_sid,
                "task": "transcribe_customer_recording"
            }

            # Define the task prompt for the agent
            task_prompt = f"""
            Transcribe the audio recording for customer {customer_id} and call {call_sid}.

            Steps to follow:
            1. Use read_recording_file tool to locate the audio file for customer {customer_id}
            2. Validate that the file exists and is accessible
            3. Use transcribe_audio tool to convert the audio to text
            4. Validate the transcription quality and confidence score
            5. Use save_transcription tool to save the results with call_sid {call_sid}
            6. Return a summary of the transcription process

            Important security requirements:
            - Only access files within the allowed data directory
            - Validate all file paths before processing
            - Handle errors gracefully and report them clearly
            - Do not attempt to access or modify files outside your permissions
            """

            # Execute through CrewAI's agentic execution system
            from crewai import Task, Crew

            # Create a proper CrewAI task
            task = Task(
                description=task_prompt,
                agent=self.agent,
                expected_output="""A JSON object containing:
                {
                  "success": true/false,
                  "transcription": {
                    "text": "transcribed text",
                    "confidence": 0.95,
                    "language": "en",
                    "provider": "provider_name"
                  },
                  "file_path": "path/to/saved/transcription",
                  "error": "error message if failed"
                }"""
            )

            # Create crew with single agent for this task
            crew = Crew(
                agents=[self.agent],
                tasks=[task],
                verbose=True
            )

            # Execute with CrewAI's agentic system
            result = crew.kickoff()

            # Parse CrewAI result
            import json
            try:
                if hasattr(result, 'raw'):
                    parsed_result = json.loads(result.raw)
                else:
                    parsed_result = json.loads(str(result))
                return parsed_result
            except (json.JSONDecodeError, AttributeError):
                # Fallback if agent didn't return JSON
                return {
                    "success": False,
                    "error": f"Agent execution completed but returned non-JSON format: {str(result)[:200]}",
                    "customer_id": customer_id,
                    "call_sid": call_sid
                }

            logger.info(f"Transcription process completed for customer: {customer_id}")
            return result

        except Exception as e:
            logger.error(f"Error in transcription process: {e}")
            return {
                "success": False,
                "error": str(e),
                "customer_id": customer_id,
                "call_sid": call_sid
            }

    def _execute_transcription_task(self, customer_id: str, call_sid: str, task_prompt: str) -> Dict[str, Any]:
        """
        Execute the actual transcription task using secure tools.

        Args:
            customer_id: Customer identifier
            call_sid: Call SID
            task_prompt: Task instructions

        Returns:
            Dict containing task results
        """
        try:
            # Step 1: Read recording file
            from app.tools.file_tools import secure_file_tools
            file_result = secure_file_tools.read_recording_file(customer_id)
            if not file_result.get("exists", False):
                return {
                    "success": False,
                    "error": file_result.get("error", "Recording file not found"),
                    "step": "read_file"
                }

            audio_file_path = file_result["file_path"]

            # Step 2: Transcribe audio
            from app.tools.api_tools import secure_api_tools
            transcription_result = secure_api_tools.transcribe_audio(audio_file_path)
            if not transcription_result.get("success", False):
                return {
                    "success": False,
                    "error": transcription_result.get("error", "Transcription failed"),
                    "step": "transcription"
                }

            # Step 3: Save transcription
            save_result = secure_file_tools.save_transcription(
                customer_id, call_sid, transcription_result
            )
            if not save_result.get("success", False):
                return {
                    "success": False,
                    "error": save_result.get("error", "Failed to save transcription"),
                    "step": "save_transcription"
                }

            # Return successful result
            return {
                "success": True,
                "customer_id": customer_id,
                "call_sid": call_sid,
                "transcription": {
                    "text": transcription_result.get("text", ""),
                    "confidence": transcription_result.get("confidence", 0.0),
                    "language": transcription_result.get("language", "en"),
                    "duration": transcription_result.get("duration"),
                    "provider": transcription_result.get("provider")
                },
                "file_path": save_result.get("file_path"),
                "completed_steps": ["read_file", "transcription", "save_transcription"]
            }

        except Exception as e:
            logger.error(f"Error executing transcription task: {e}")
            return {
                "success": False,
                "error": str(e),
                "step": "execution"
            }