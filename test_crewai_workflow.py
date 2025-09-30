#!/usr/bin/env python3
"""Comprehensive unit tests for CrewAI workflow components."""

import unittest
import asyncio
import json
import os
import tempfile
import shutil
from unittest.mock import Mock, patch, AsyncMock, MagicMock
from datetime import datetime

import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '.'))

from app.agents.crew_manager import CrewManager
from app.tasks.transcription_task import TranscriptionTask
from app.tasks.analysis_task import AnalysisTask


class TestCrewAIWorkflow(unittest.TestCase):
    """Test suite for CrewAI workflow components."""

    def setUp(self):
        """Set up test fixtures."""
        self.test_customer_id = "test_customer_001"
        self.test_call_sid = "CA1234567890abcdef"
        self.test_context = {
            "call_duration": "120",
            "call_status": "completed",
            "webhook_timestamp": "2025-09-17T13:21:41.663246",
            "from_number": "+1234567890",
            "to_number": "+1987654321"
        }

        # Create temporary directory for test files
        self.test_dir = tempfile.mkdtemp()

        # Mock data
        self.mock_transcription_result = {
            "success": True,
            "customer_id": self.test_customer_id,
            "call_sid": self.test_call_sid,
            "transcription": {
                "text": "I am very satisfied with the service. It was excellent and exceeded my expectations.",
                "confidence": 0.95,
                "language": "en-US",
                "duration": 10.5
            },
            "file_path": f"{self.test_dir}/recording.wav",
            "processing_time": 15.2
        }

        self.mock_analysis_result = {
            "success": True,
            "customer_id": self.test_customer_id,
            "call_sid": self.test_call_sid,
            "analysis": {
                "satisfaction_score": 9.2,
                "sentiment": "positive",
                "confidence": 0.88,
                "key_insights": [
                    "Customer expressed high satisfaction",
                    "Service exceeded expectations",
                    "Very positive feedback overall"
                ],
                "recommendations": [
                    "Continue current service approach",
                    "Share positive feedback with team"
                ]
            },
            "processing_time": 8.7
        }

    def tearDown(self):
        """Clean up test fixtures."""
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_crew_manager_initialization(self):
        """Test CrewManager initialization."""
        crew_manager = CrewManager()

        self.assertEqual(crew_manager.name, "CrewManager")
        self.assertEqual(crew_manager.max_concurrent_crews, 5)
        self.assertEqual(crew_manager.max_execution_time, 600)
        self.assertEqual(crew_manager.max_retries, 2)
        self.assertIsInstance(crew_manager.active_crews, dict)
        self.assertIsInstance(crew_manager.execution_metrics, list)
        self.assertIsInstance(crew_manager.security_violations, list)

    def test_input_validation_valid_inputs(self):
        """Test input validation with valid inputs."""
        crew_manager = CrewManager()

        result = crew_manager._validate_inputs(
            self.test_customer_id,
            self.test_call_sid,
            self.test_context
        )

        self.assertTrue(result["valid"])
        self.assertNotIn("error", result)

    def test_input_validation_invalid_customer_id(self):
        """Test input validation with invalid customer ID."""
        crew_manager = CrewManager()

        # Test empty customer ID
        result = crew_manager._validate_inputs("", self.test_call_sid, self.test_context)
        self.assertFalse(result["valid"])
        self.assertIn("Invalid customer_id format", result["error"])

        # Test non-string customer ID
        result = crew_manager._validate_inputs(123, self.test_call_sid, self.test_context)
        self.assertFalse(result["valid"])
        self.assertIn("Invalid customer_id format", result["error"])

        # Test customer ID with invalid characters
        result = crew_manager._validate_inputs("customer@#$", self.test_call_sid, self.test_context)
        self.assertFalse(result["valid"])
        self.assertIn("invalid characters", result["error"])

    def test_input_validation_invalid_call_sid(self):
        """Test input validation with invalid call SID."""
        crew_manager = CrewManager()

        # Test empty call SID
        result = crew_manager._validate_inputs(self.test_customer_id, "", self.test_context)
        self.assertFalse(result["valid"])
        self.assertIn("Invalid call_sid format", result["error"])

        # Test call SID with invalid characters
        result = crew_manager._validate_inputs(self.test_customer_id, "CA!@#$", self.test_context)
        self.assertFalse(result["valid"])
        self.assertIn("invalid characters", result["error"])

    def test_input_validation_injection_patterns(self):
        """Test input validation against injection patterns."""
        crew_manager = CrewManager()

        malicious_context = {
            "call_duration": "120",
            "malicious": "<script>alert('xss')</script>"
        }

        result = crew_manager._validate_inputs(
            self.test_customer_id,
            self.test_call_sid,
            malicious_context
        )

        self.assertFalse(result["valid"])
        self.assertIn("unsafe content", result["error"])

    def test_transcription_task_creation(self):
        """Test transcription task creation."""
        transcription_task = TranscriptionTask()
        mock_agent = Mock()
        mock_agent.tools = []

        task = transcription_task.create_task(
            agent=mock_agent,
            customer_id=self.test_customer_id,
            call_sid=self.test_call_sid,
            context=self.test_context
        )

        self.assertIsNotNone(task)
        self.assertEqual(task.agent, mock_agent)
        self.assertIn(self.test_customer_id, task.description)
        self.assertIn(self.test_call_sid, task.description)

    def test_transcription_task_validation_valid_output(self):
        """Test transcription task output validation with valid data."""
        transcription_task = TranscriptionTask()

        result = transcription_task.validate_output(self.mock_transcription_result)

        self.assertTrue(result["valid"])

    def test_transcription_task_validation_missing_fields(self):
        """Test transcription task output validation with missing fields."""
        transcription_task = TranscriptionTask()

        # Test missing success field
        invalid_result = {"customer_id": self.test_customer_id}
        result = transcription_task.validate_output(invalid_result)
        self.assertFalse(result["valid"])
        self.assertIn("Missing required field: success", result["error"])

    def test_transcription_task_validation_empty_transcription(self):
        """Test transcription task output validation with empty transcription."""
        transcription_task = TranscriptionTask()

        invalid_result = {
            "success": True,
            "customer_id": self.test_customer_id,
            "call_sid": self.test_call_sid,
            "transcription": {
                "text": "",
                "confidence": 0.5
            }
        }

        result = transcription_task.validate_output(invalid_result)
        self.assertFalse(result["valid"])
        self.assertIn("Empty transcription text", result["error"])

    def test_analysis_task_creation(self):
        """Test analysis task creation."""
        analysis_task = AnalysisTask()
        mock_agent = Mock()
        mock_agent.tools = []

        task = analysis_task.create_task(
            agent=mock_agent,
            customer_id=self.test_customer_id,
            call_sid=self.test_call_sid,
            transcription_result=self.mock_transcription_result,
            context=self.test_context
        )

        self.assertIsNotNone(task)
        self.assertEqual(task.agent, mock_agent)
        self.assertIn(self.test_customer_id, task.description)
        self.assertIn(self.test_call_sid, task.description)

    def test_analysis_task_transcription_input_validation(self):
        """Test analysis task transcription input validation."""
        analysis_task = AnalysisTask()

        # Test valid transcription
        result = analysis_task._validate_transcription_input(self.mock_transcription_result)
        self.assertTrue(result["valid"])

        # Test failed transcription
        failed_transcription = {"success": False, "error": "Transcription failed"}
        result = analysis_task._validate_transcription_input(failed_transcription)
        self.assertFalse(result["valid"])
        self.assertIn("not successful", result["error"])

        # Test empty transcription text
        empty_transcription = {
            "success": True,
            "transcription": {"text": "", "confidence": 0.5}
        }
        result = analysis_task._validate_transcription_input(empty_transcription)
        self.assertFalse(result["valid"])
        self.assertIn("Empty transcription text", result["error"])

    def test_analysis_task_validation_valid_output(self):
        """Test analysis task output validation with valid data."""
        analysis_task = AnalysisTask()

        result = analysis_task.validate_output(self.mock_analysis_result)

        self.assertTrue(result["valid"])

    def test_analysis_task_validation_invalid_satisfaction_score(self):
        """Test analysis task output validation with invalid satisfaction score."""
        analysis_task = AnalysisTask()

        # Test score out of range
        invalid_result = {
            "success": True,
            "customer_id": self.test_customer_id,
            "call_sid": self.test_call_sid,
            "analysis": {
                "satisfaction_score": 15.0,  # Invalid: > 10.0
                "sentiment": "positive",
                "confidence": 0.8,
                "key_insights": []
            }
        }

        result = analysis_task.validate_output(invalid_result)
        self.assertFalse(result["valid"])
        self.assertIn("Invalid satisfaction score", result["error"])

    def test_analysis_task_validation_invalid_sentiment(self):
        """Test analysis task output validation with invalid sentiment."""
        analysis_task = AnalysisTask()

        invalid_result = {
            "success": True,
            "customer_id": self.test_customer_id,
            "call_sid": self.test_call_sid,
            "analysis": {
                "satisfaction_score": 8.5,
                "sentiment": "invalid_sentiment",  # Invalid sentiment
                "confidence": 0.8,
                "key_insights": []
            }
        }

        result = analysis_task.validate_output(invalid_result)
        self.assertFalse(result["valid"])
        self.assertIn("Invalid sentiment", result["error"])

    def test_analysis_task_validation_too_many_insights(self):
        """Test analysis task output validation with too many insights."""
        analysis_task = AnalysisTask()

        invalid_result = {
            "success": True,
            "customer_id": self.test_customer_id,
            "call_sid": self.test_call_sid,
            "analysis": {
                "satisfaction_score": 8.5,
                "sentiment": "positive",
                "confidence": 0.8,
                "key_insights": [f"Insight {i}" for i in range(15)]  # Too many insights
            }
        }

        result = analysis_task.validate_output(invalid_result)
        self.assertFalse(result["valid"])
        self.assertIn("Invalid key insights", result["error"])

    @patch('app.agents.crew_manager.crew_manager.transcription_agent')
    @patch('app.agents.crew_manager.crew_manager.satisfaction_agent')
    def test_crew_manager_concurrent_limit(self, mock_satisfaction_agent, mock_transcription_agent):
        """Test concurrent execution limits."""
        crew_manager = CrewManager()
        crew_manager.max_concurrent_crews = 1

        # Fill up concurrent slots
        crew_manager.active_crews["existing_execution"] = {
            "customer_id": "existing_customer",
            "call_sid": "existing_call",
            "start_time": datetime.now().timestamp(),
            "status": "executing"
        }

        # Try to execute another workflow
        async def test_concurrent_limit():
            result = await crew_manager.process_call_completion(
                self.test_customer_id,
                self.test_call_sid,
                self.test_context
            )
            return result

        result = asyncio.run(test_concurrent_limit())

        self.assertFalse(result["success"])
        self.assertIn("concurrent execution limit", result["error"])

    def test_crew_manager_metrics_collection(self):
        """Test metrics collection functionality."""
        crew_manager = CrewManager()

        # Add some test metrics
        test_metrics = [
            {
                "execution_id": "test_1",
                "success": True,
                "execution_time": 30.5,
                "timestamp": datetime.utcnow().isoformat(),
                "phases_completed": ["transcription", "analysis"]
            },
            {
                "execution_id": "test_2",
                "success": False,
                "execution_time": 15.2,
                "timestamp": datetime.utcnow().isoformat(),
                "phases_completed": ["transcription"],
                "error": "Analysis failed"
            }
        ]

        crew_manager.execution_metrics = test_metrics

        metrics = crew_manager.get_metrics()

        self.assertEqual(metrics["summary"]["total_executions"], 2)
        self.assertEqual(metrics["summary"]["successful_executions"], 1)
        self.assertEqual(metrics["summary"]["failed_executions"], 1)
        self.assertEqual(metrics["summary"]["success_rate"], 0.5)

    def test_crew_manager_security_violation_recording(self):
        """Test security violation recording."""
        crew_manager = CrewManager()

        execution_id = "test_execution"
        violation_type = "injection_attempt"
        details = "Potential SQL injection detected"

        crew_manager._record_security_violation(execution_id, violation_type, details)

        self.assertEqual(len(crew_manager.security_violations), 1)
        violation = crew_manager.security_violations[0]
        self.assertEqual(violation["execution_id"], execution_id)
        self.assertEqual(violation["violation_type"], violation_type)
        self.assertEqual(violation["details"], details)

    def test_path_traversal_validation(self):
        """Test path traversal attack prevention."""
        transcription_task = TranscriptionTask()

        # Test valid path
        valid_output = {
            "success": True,
            "customer_id": self.test_customer_id,
            "call_sid": self.test_call_sid,
            "file_path": "/var/projects/radicle/voiceagent/data/recordings/test.wav",
            "transcription": {"text": "test", "confidence": 0.8}
        }
        result = transcription_task._validate_no_path_traversal(valid_output)
        self.assertTrue(result["valid"])

        # Test path traversal attempt
        malicious_output = {
            "file_path": "../../etc/passwd"
        }
        result = transcription_task._validate_no_path_traversal(malicious_output)
        self.assertFalse(result["valid"])

    def test_injection_content_validation(self):
        """Test injection content validation."""
        analysis_task = AnalysisTask()

        # Test valid insights
        valid_output = {
            "analysis": {
                "key_insights": [
                    "Customer is satisfied",
                    "Service quality is good"
                ]
            }
        }
        result = analysis_task._validate_no_injection_content(valid_output)
        self.assertTrue(result["valid"])

        # Test malicious insights
        malicious_output = {
            "analysis": {
                "key_insights": [
                    "Customer is satisfied",
                    "<script>alert('xss')</script>"
                ]
            }
        }
        result = analysis_task._validate_no_injection_content(malicious_output)
        self.assertFalse(result["valid"])


class TestCrewAIIntegration(unittest.TestCase):
    """Integration tests for CrewAI workflow."""

    def setUp(self):
        """Set up integration test fixtures."""
        self.test_customer_id = "integration_test_001"
        self.test_call_sid = "CA_integration_test"
        self.test_context = {
            "call_duration": "45",
            "call_status": "completed"
        }

    @patch('app.agents.transcription_agent.TranscriptionAgent')
    @patch('app.agents.satisfaction_agent.SatisfactionAgent')
    async def test_full_workflow_success(self, mock_satisfaction_agent, mock_transcription_agent):
        """Test complete workflow success scenario."""
        # Mock agents and their responses
        mock_transcription_agent.return_value.agent.tools = []
        mock_satisfaction_agent.return_value.agent.tools = []

        # Mock successful transcription result
        mock_transcription_result = {
            "success": True,
            "customer_id": self.test_customer_id,
            "call_sid": self.test_call_sid,
            "transcription": {
                "text": "The service was excellent and I am very satisfied.",
                "confidence": 0.92,
                "language": "en-US"
            },
            "processing_time": 12.5
        }

        # Mock successful analysis result
        mock_analysis_result = {
            "success": True,
            "customer_id": self.test_customer_id,
            "call_sid": self.test_call_sid,
            "analysis": {
                "satisfaction_score": 9.1,
                "sentiment": "positive",
                "confidence": 0.89,
                "key_insights": [
                    "Customer expressed high satisfaction",
                    "Service quality exceeded expectations"
                ]
            }
        }

        crew_manager = CrewManager()

        with patch.object(crew_manager, '_execute_transcription_phase', return_value=mock_transcription_result):
            with patch.object(crew_manager, '_execute_analysis_phase', return_value=mock_analysis_result):
                result = await crew_manager.process_call_completion(
                    self.test_customer_id,
                    self.test_call_sid,
                    self.test_context
                )

        self.assertTrue(result["success"])
        self.assertEqual(result["customer_id"], self.test_customer_id)
        self.assertEqual(result["call_sid"], self.test_call_sid)
        self.assertIn("transcription_result", result)
        self.assertIn("analysis_result", result)
        self.assertEqual(len(result["completed_phases"]), 2)

    async def test_workflow_transcription_failure(self):
        """Test workflow with transcription failure."""
        crew_manager = CrewManager()

        # Mock failed transcription
        mock_transcription_result = {
            "success": False,
            "error": "Audio file not found",
            "phase": "transcription_execution"
        }

        with patch.object(crew_manager, '_execute_transcription_phase', return_value=mock_transcription_result):
            result = await crew_manager.process_call_completion(
                self.test_customer_id,
                self.test_call_sid,
                self.test_context
            )

        self.assertFalse(result["success"])
        self.assertEqual(result["phase"], "transcription")
        self.assertIn("Audio file not found", result["error"])

    async def test_workflow_analysis_failure(self):
        """Test workflow with analysis failure."""
        crew_manager = CrewManager()

        # Mock successful transcription
        mock_transcription_result = {
            "success": True,
            "customer_id": self.test_customer_id,
            "call_sid": self.test_call_sid,
            "transcription": {
                "text": "Test transcription",
                "confidence": 0.8
            }
        }

        # Mock failed analysis
        mock_analysis_result = {
            "success": False,
            "error": "LLM API rate limit exceeded",
            "phase": "analysis_execution"
        }

        with patch.object(crew_manager, '_execute_transcription_phase', return_value=mock_transcription_result):
            with patch.object(crew_manager, '_execute_analysis_phase', return_value=mock_analysis_result):
                result = await crew_manager.process_call_completion(
                    self.test_customer_id,
                    self.test_call_sid,
                    self.test_context
                )

        self.assertFalse(result["success"])
        self.assertEqual(result["phase"], "analysis")
        self.assertIn("rate limit", result["error"])
        # Should include partial results
        self.assertIn("transcription_result", result)


if __name__ == '__main__':
    # Configure test logging
    import logging
    logging.basicConfig(level=logging.DEBUG)

    # Run the tests
    unittest.main(verbosity=2)