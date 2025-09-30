"""CrewAI manager with comprehensive security controls and monitoring."""

import asyncio
import logging
import time
from typing import Dict, Any, Optional, List
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError

from crewai import Crew, Process

from .transcription_agent import TranscriptionAgent
from .satisfaction_agent import SatisfactionAgent
from app.tasks.transcription_task import TranscriptionTask
from app.tasks.analysis_task import AnalysisTask
from app.config.provider_config import provider_config
from app.providers.rate_limiter import global_rate_limiter

logger = logging.getLogger(__name__)


class CrewManager:
    """Secure CrewAI manager with comprehensive security controls."""

    def __init__(self):
        """Initialize crew manager with security configuration."""
        self.name = "CrewManager"
        self.transcription_agent = TranscriptionAgent()
        self.satisfaction_agent = SatisfactionAgent()
        self.transcription_task = TranscriptionTask()
        self.analysis_task = AnalysisTask()

        # Security configuration
        self.max_concurrent_crews = 5
        self.max_execution_time = 600  # 10 minutes total timeout
        self.max_retries = 2

        # Monitoring
        self.active_crews = {}
        self.execution_metrics = []
        self.security_violations = []

        logger.info("CrewManager initialized with security controls")

    async def process_call_completion(self,
                                     customer_id: str,
                                     call_sid: str,
                                     context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Process call completion with secure workflow execution.

        Args:
            customer_id: Customer identifier
            call_sid: Call SID for tracking
            context: Optional context data

        Returns:
            Dict containing workflow results
        """
        start_time = time.time()
        execution_id = f"{customer_id}_{call_sid}_{int(start_time)}"

        try:
            # Validate inputs with comprehensive security checks
            validation_result = self._validate_inputs(customer_id, call_sid, context)
            if not validation_result["valid"]:
                return {
                    "success": False,
                    "error": validation_result["error"],
                    "execution_id": execution_id,
                    "customer_id": customer_id,
                    "call_sid": call_sid
                }

            # Check concurrent execution limits
            if len(self.active_crews) >= self.max_concurrent_crews:
                logger.warning(f"Concurrent crew limit reached: {len(self.active_crews)}")
                return {
                    "success": False,
                    "error": "System busy - concurrent execution limit reached",
                    "execution_id": execution_id,
                    "retry_after": 60
                }

            # Register active crew
            self.active_crews[execution_id] = {
                "customer_id": customer_id,
                "call_sid": call_sid,
                "start_time": start_time,
                "status": "initializing"
            }

            logger.info(f"Starting secure workflow for customer: {customer_id}, call: {call_sid}")

            # Execute workflow with timeout
            result = await self._execute_secure_workflow(
                customer_id, call_sid, execution_id, context
            )

            # Update execution metrics
            execution_time = time.time() - start_time
            self._record_execution_metrics(execution_id, result, execution_time)

            logger.info(f"Workflow completed for execution: {execution_id} in {execution_time:.2f}s")
            return result

        except Exception as e:
            logger.error(f"Error in workflow execution: {e}")
            return {
                "success": False,
                "error": str(e),
                "execution_id": execution_id,
                "customer_id": customer_id,
                "call_sid": call_sid
            }
        finally:
            # Cleanup active crew
            self.active_crews.pop(execution_id, None)

    def _validate_inputs(self,
                        customer_id: str,
                        call_sid: str,
                        context: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Comprehensive input validation with security checks.

        Args:
            customer_id: Customer identifier
            call_sid: Call SID
            context: Optional context data

        Returns:
            Dict containing validation results
        """
        try:
            # Basic format validation
            if not customer_id or not isinstance(customer_id, str):
                return {"valid": False, "error": "Invalid customer_id format"}

            if not call_sid or not isinstance(call_sid, str):
                return {"valid": False, "error": "Invalid call_sid format"}

            # Security pattern validation
            if not customer_id.replace('-', '').replace('_', '').isalnum():
                return {"valid": False, "error": "Customer_id contains invalid characters"}

            if not call_sid.replace('-', '').replace('_', '').isalnum():
                return {"valid": False, "error": "Call_sid contains invalid characters"}

            # Length validation
            if len(customer_id) > 50 or len(call_sid) > 50:
                return {"valid": False, "error": "ID length exceeds maximum allowed"}

            # Context validation if provided
            if context is not None:
                if not isinstance(context, dict):
                    return {"valid": False, "error": "Context must be a dictionary"}

                if len(str(context)) > 10000:  # 10KB limit
                    return {"valid": False, "error": "Context size too large"}

                # Check for injection patterns in context
                context_str = str(context).lower()
                injection_patterns = ['<script', 'javascript:', 'eval(', 'exec(', 'import ']
                for pattern in injection_patterns:
                    if pattern in context_str:
                        logger.warning(f"Potential injection pattern in context: {pattern}")
                        return {"valid": False, "error": "Potentially unsafe content in context"}

            return {"valid": True}

        except Exception as e:
            logger.error(f"Input validation error: {e}")
            return {"valid": False, "error": str(e)}

    async def _execute_secure_workflow(self,
                                      customer_id: str,
                                      call_sid: str,
                                      execution_id: str,
                                      context: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Execute the secure CrewAI workflow.

        Args:
            customer_id: Customer identifier
            call_sid: Call SID
            execution_id: Execution tracking ID
            context: Optional context data

        Returns:
            Dict containing workflow results
        """
        try:
            # Update status
            self.active_crews[execution_id]["status"] = "executing"

            # Create secure tasks
            transcription_task = self.transcription_task.create_task(
                agent=self.transcription_agent.agent,
                customer_id=customer_id,
                call_sid=call_sid,
                context=context
            )

            # Execute transcription phase with timeout
            logger.info(f"Starting transcription phase for execution: {execution_id}")
            transcription_result = await self._execute_with_timeout(
                self._execute_transcription_phase,
                args=(transcription_task, customer_id, call_sid),
                timeout=300  # 5 minutes for transcription
            )

            if not transcription_result.get("success", False):
                return {
                    "success": False,
                    "error": transcription_result.get("error", "Transcription failed"),
                    "phase": "transcription",
                    "execution_id": execution_id,
                    "customer_id": customer_id,
                    "call_sid": call_sid
                }

            # Validate transcription output
            validation_result = self.transcription_task.validate_output(transcription_result)
            if not validation_result["valid"]:
                self._record_security_violation(execution_id, "transcription_validation", validation_result["error"])
                return {
                    "success": False,
                    "error": f"Transcription validation failed: {validation_result['error']}",
                    "phase": "transcription_validation",
                    "execution_id": execution_id
                }

            # Create analysis task with transcription results
            analysis_task = self.analysis_task.create_task(
                agent=self.satisfaction_agent.agent,
                customer_id=customer_id,
                call_sid=call_sid,
                transcription_result=transcription_result,
                context=context
            )

            # Execute analysis phase with timeout
            logger.info(f"Starting analysis phase for execution: {execution_id}")
            analysis_result = await self._execute_with_timeout(
                self._execute_analysis_phase,
                args=(analysis_task, customer_id, call_sid, transcription_result),
                timeout=300  # 5 minutes for analysis
            )

            if not analysis_result.get("success", False):
                return {
                    "success": False,
                    "error": analysis_result.get("error", "Analysis failed"),
                    "phase": "analysis",
                    "execution_id": execution_id,
                    "customer_id": customer_id,
                    "call_sid": call_sid,
                    "transcription_result": transcription_result  # Include partial results
                }

            # Validate analysis output
            validation_result = self.analysis_task.validate_output(analysis_result)
            if not validation_result["valid"]:
                self._record_security_violation(execution_id, "analysis_validation", validation_result["error"])
                return {
                    "success": False,
                    "error": f"Analysis validation failed: {validation_result['error']}",
                    "phase": "analysis_validation",
                    "execution_id": execution_id
                }

            # Return complete successful result
            return {
                "success": True,
                "execution_id": execution_id,
                "customer_id": customer_id,
                "call_sid": call_sid,
                "transcription_result": transcription_result,
                "analysis_result": analysis_result,
                "completed_phases": ["transcription", "analysis"],
                "total_processing_time": time.time() - self.active_crews[execution_id]["start_time"]
            }

        except Exception as e:
            logger.error(f"Error in secure workflow execution: {e}")
            return {
                "success": False,
                "error": str(e),
                "execution_id": execution_id,
                "phase": "workflow_execution"
            }

    async def _execute_with_timeout(self, func, args, timeout: int):
        """Execute function with timeout protection."""
        try:
            loop = asyncio.get_event_loop()
            with ThreadPoolExecutor() as executor:
                future = loop.run_in_executor(executor, func, *args)
                result = await asyncio.wait_for(future, timeout=timeout)
                return result
        except asyncio.TimeoutError:
            logger.error(f"Function {func.__name__} timed out after {timeout} seconds")
            raise Exception(f"Operation timed out after {timeout} seconds")

    def _execute_transcription_phase(self, transcription_task, customer_id: str, call_sid: str) -> Dict[str, Any]:
        """Execute transcription phase using CrewAI's agentic execution."""
        try:
            # Create crew with transcription agent and task
            crew = Crew(
                agents=[self.transcription_agent.agent],
                tasks=[transcription_task],
                process=Process.sequential,
                verbose=True
            )

            # Execute with CrewAI
            result = crew.kickoff()

            # Parse result
            import json
            try:
                if hasattr(result, 'raw'):
                    parsed_result = json.loads(result.raw)
                elif hasattr(result, 'json'):
                    parsed_result = result.json()
                else:
                    parsed_result = json.loads(str(result))

                return parsed_result
            except (json.JSONDecodeError, AttributeError):
                return {
                    "success": False,
                    "error": f"Transcription agent returned non-JSON result: {str(result)[:200]}",
                    "phase": "transcription_result_parsing"
                }

        except Exception as e:
            logger.error(f"Transcription phase error: {e}")
            return {
                "success": False,
                "error": str(e),
                "phase": "transcription_execution"
            }

    def _execute_analysis_phase(self,
                               analysis_task,
                               customer_id: str,
                               call_sid: str,
                               transcription_result: Dict[str, Any]) -> Dict[str, Any]:
        """Execute analysis phase using CrewAI's agentic execution."""
        try:
            # Create crew with analysis agent and task
            crew = Crew(
                agents=[self.satisfaction_agent.agent],
                tasks=[analysis_task],
                process=Process.sequential,
                verbose=True
            )

            # Execute with CrewAI
            result = crew.kickoff()

            # Parse result
            import json
            try:
                if hasattr(result, 'raw'):
                    parsed_result = json.loads(result.raw)
                elif hasattr(result, 'json'):
                    parsed_result = result.json()
                else:
                    parsed_result = json.loads(str(result))

                return parsed_result
            except (json.JSONDecodeError, AttributeError):
                return {
                    "success": False,
                    "error": f"Analysis agent returned non-JSON result: {str(result)[:200]}",
                    "phase": "analysis_result_parsing"
                }

        except Exception as e:
            logger.error(f"Analysis phase error: {e}")
            return {
                "success": False,
                "error": str(e),
                "phase": "analysis_execution"
            }

    def _record_execution_metrics(self,
                                 execution_id: str,
                                 result: Dict[str, Any],
                                 execution_time: float) -> None:
        """Record execution metrics for monitoring."""
        try:
            metrics = {
                "execution_id": execution_id,
                "success": result.get("success", False),
                "execution_time": execution_time,
                "timestamp": datetime.utcnow().isoformat(),
                "phases_completed": result.get("completed_phases", []),
                "error": result.get("error") if not result.get("success", False) else None
            }

            self.execution_metrics.append(metrics)

            # Keep only last 100 metrics for memory management
            if len(self.execution_metrics) > 100:
                self.execution_metrics = self.execution_metrics[-100:]

            logger.info(f"Recorded execution metrics for {execution_id}")

        except Exception as e:
            logger.error(f"Error recording execution metrics: {e}")

    def _record_security_violation(self,
                                  execution_id: str,
                                  violation_type: str,
                                  details: str) -> None:
        """Record security violations for monitoring."""
        try:
            violation = {
                "execution_id": execution_id,
                "violation_type": violation_type,
                "details": details,
                "timestamp": datetime.utcnow().isoformat()
            }

            self.security_violations.append(violation)

            # Keep only last 50 violations for memory management
            if len(self.security_violations) > 50:
                self.security_violations = self.security_violations[-50:]

            logger.error(f"Security violation recorded: {violation_type} - {details}")

        except Exception as e:
            logger.error(f"Error recording security violation: {e}")

    def get_status(self) -> Dict[str, Any]:
        """Get current status of the crew manager."""
        return {
            "active_crews": len(self.active_crews),
            "max_concurrent_crews": self.max_concurrent_crews,
            "total_executions": len(self.execution_metrics),
            "security_violations": len(self.security_violations),
            "provider_config": {
                "transcription_provider": provider_config.transcription_provider.value,
                "llm_provider": provider_config.llm_provider.value,
                "rate_limiting_enabled": provider_config.enable_rate_limiting
            },
            "rate_limiter_status": global_rate_limiter.get_all_status()
        }

    def get_metrics(self) -> Dict[str, Any]:
        """Get execution metrics for monitoring."""
        if not self.execution_metrics:
            return {"metrics": [], "summary": {}}

        successful_executions = [m for m in self.execution_metrics if m["success"]]
        failed_executions = [m for m in self.execution_metrics if not m["success"]]

        avg_execution_time = sum(m["execution_time"] for m in successful_executions) / len(successful_executions) if successful_executions else 0

        return {
            "metrics": self.execution_metrics[-10:],  # Last 10 executions
            "summary": {
                "total_executions": len(self.execution_metrics),
                "successful_executions": len(successful_executions),
                "failed_executions": len(failed_executions),
                "success_rate": len(successful_executions) / len(self.execution_metrics) if self.execution_metrics else 0,
                "average_execution_time": avg_execution_time,
                "security_violations": len(self.security_violations)
            },
            "security_violations": self.security_violations[-5:]  # Last 5 violations
        }


# Global crew manager instance
crew_manager = CrewManager()