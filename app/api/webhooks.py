from fastapi import APIRouter, Request, HTTPException, Form
from fastapi.responses import Response
from typing import Optional
import logging

from app.services.twilio_service import twilio_service
from app.services.file_service import file_service
from app.services.audio_service import audio_service
from app.agents.crew_manager import crew_manager

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/webhook/voice/{customer_id}")
async def handle_voice_call(customer_id: str, request: Request):
    """Handle incoming voice call and provide initial TwiML response"""
    try:
        # Get customer information
        customer = await file_service.get_customer_by_id(customer_id)
        if not customer:
            logger.error(f"Customer not found: {customer_id}")
            twiml = twilio_service.generate_error_twiml("error")
            return Response(content=twiml, media_type="application/xml")
        
        # Generate greeting TwiML
        twiml = twilio_service.generate_greeting_twiml(customer)
        return Response(content=twiml, media_type="application/xml")
        
    except Exception as e:
        logger.error(f"Error in voice webhook for customer {customer_id}: {e}")
        twiml = twilio_service.generate_error_twiml("error")
        return Response(content=twiml, media_type="application/xml")


@router.post("/webhook/start-questions/{customer_id}")
async def start_questions(customer_id: str, request: Request):
    """Start the question sequence for a customer"""
    try:
        # Get customer information
        customer = await file_service.get_customer_by_id(customer_id)
        if not customer:
            logger.error(f"Customer not found: {customer_id}")
            twiml = twilio_service.generate_error_twiml("error")
            return Response(content=twiml, media_type="application/xml")
        
        # Start with the first question (index 0)
        twiml = twilio_service.generate_question_twiml(customer, 0)
        return Response(content=twiml, media_type="application/xml")
        
    except Exception as e:
        logger.error(f"Error starting questions for customer {customer_id}: {e}")
        twiml = twilio_service.generate_error_twiml("error")
        return Response(content=twiml, media_type="application/xml")


@router.post("/webhook/process-response/{customer_id}/{question_index}")
async def process_response(customer_id: str, question_index: int, request: Request):
    """Process a recorded response and continue to next question"""
    try:
        # Get form data from Twilio
        form_data = await request.form()
        recording_url = form_data.get("RecordingUrl")
        recording_sid = form_data.get("RecordingSid")
        recording_duration = form_data.get("RecordingDuration")
        
        logger.info(f"Processing response for customer {customer_id}, question {question_index}")
        logger.info(f"Recording URL: {recording_url}, SID: {recording_sid}, Duration: {recording_duration}")
        
        # Get customer information
        customer = await file_service.get_customer_by_id(customer_id)
        if not customer:
            logger.error(f"Customer not found: {customer_id}")
            twiml = twilio_service.generate_error_twiml("error")
            return Response(content=twiml, media_type="application/xml")
        
        # Process the recording if available
        if recording_url and recording_sid:
            # Download and save the recording
            filename = await audio_service.process_twilio_recording(
                customer_id, question_index, recording_url, recording_sid
            )
            
            if filename:
                # Update call record with recording info
                await twilio_service.handle_recording_completion(
                    customer_id, question_index, recording_url, recording_sid
                )
            else:
                logger.error(f"Failed to process recording for customer {customer_id}")
        
        # Move to next question
        next_question_index = question_index + 1
        twiml = twilio_service.generate_question_twiml(customer, next_question_index)
        
        return Response(content=twiml, media_type="application/xml")
        
    except Exception as e:
        logger.error(f"Error processing response for customer {customer_id}: {e}")
        twiml = twilio_service.generate_error_twiml("error")
        return Response(content=twiml, media_type="application/xml")


@router.post("/webhook/call-status")
async def handle_call_status(request: Request):
    """Handle call status updates from Twilio and trigger CrewAI workflow for completed calls"""
    try:
        # Get form data from Twilio
        form_data = await request.form()
        call_sid = form_data.get("CallSid")
        call_status = form_data.get("CallStatus")
        call_duration = form_data.get("CallDuration")

        logger.info(f"Call status update: {call_sid} -> {call_status} (duration: {call_duration})")

        if call_sid and call_status:
            # Update call record
            await twilio_service.handle_call_status_update(call_sid, call_status, call_duration)

            # Trigger CrewAI workflow for completed calls
            if call_status == "completed" and call_duration and int(call_duration) > 0:
                try:
                    # Extract customer_id from call record
                    customer_id = await _extract_customer_id_from_call(call_sid)

                    if customer_id:
                        logger.info(f"Triggering CrewAI workflow for completed call: {call_sid}, customer: {customer_id}")

                        # Create context for the workflow
                        context = {
                            "call_duration": call_duration,
                            "call_status": call_status,
                            "webhook_timestamp": form_data.get("Timestamp"),
                            "from_number": form_data.get("From"),
                            "to_number": form_data.get("To")
                        }

                        # Trigger async workflow (non-blocking)
                        import asyncio
                        asyncio.create_task(_trigger_crewai_workflow_async(customer_id, call_sid, context))

                        logger.info(f"CrewAI workflow triggered successfully for call: {call_sid}")
                    else:
                        logger.warning(f"Could not extract customer_id for call: {call_sid}")

                except Exception as workflow_error:
                    logger.error(f"Error triggering CrewAI workflow: {workflow_error}")
                    # Don't fail the webhook response due to workflow errors

        # Return empty response (Twilio doesn't need TwiML for status callbacks)
        return Response(content="", status_code=200)

    except Exception as e:
        logger.error(f"Error handling call status: {e}")
        return Response(content="", status_code=500)


@router.post("/webhook/recording-status")
async def handle_recording_status(request: Request):
    """Handle recording status updates from Twilio"""
    try:
        # Get form data from Twilio
        form_data = await request.form()
        recording_sid = form_data.get("RecordingSid")
        recording_status = form_data.get("RecordingStatus")
        recording_url = form_data.get("RecordingUrl")
        
        logger.info(f"Recording status update: {recording_sid} -> {recording_status}")
        
        # Log for debugging - we mainly handle recordings in process-response
        if recording_status == "completed":
            logger.info(f"Recording completed: {recording_sid} at {recording_url}")
        
        # Return empty response
        return Response(content="", status_code=200)
        
    except Exception as e:
        logger.error(f"Error handling recording status: {e}")
        return Response(content="", status_code=500)


# Additional webhook for handling DTMF/keypress inputs
@router.post("/webhook/gather/{customer_id}")
async def handle_gather(customer_id: str, request: Request):
    """Handle DTMF input from customer during call"""
    try:
        # Get form data from Twilio
        form_data = await request.form()
        digits = form_data.get("Digits")
        
        logger.info(f"Gathered input from customer {customer_id}: {digits}")
        
        # Get customer information
        customer = await file_service.get_customer_by_id(customer_id)
        if not customer:
            logger.error(f"Customer not found: {customer_id}")
            twiml = twilio_service.generate_error_twiml("error")
            return Response(content=twiml, media_type="application/xml")
        
        # For now, any digit input continues to questions
        # In future, could handle specific inputs (like 1 for yes, 2 for no, etc.)
        twiml = twilio_service.generate_question_twiml(customer, 0)
        return Response(content=twiml, media_type="application/xml")
        
    except Exception as e:
        logger.error(f"Error handling gather for customer {customer_id}: {e}")
        twiml = twilio_service.generate_error_twiml("error")
        return Response(content=twiml, media_type="application/xml")


# Test webhook for development
@router.get("/webhook/test")
async def test_webhook():
    """Test endpoint to verify webhook connectivity"""
    return {
        "message": "Webhook is working",
        "timestamp": "2024-01-15T12:00:00Z",
        "service": "voice-agent"
    }


@router.post("/webhook/test")
async def test_webhook_post(request: Request):
    """Test endpoint for POST webhook verification"""
    try:
        form_data = await request.form()
        return {
            "message": "POST webhook is working",
            "received_data": dict(form_data),
            "content_type": request.headers.get("content-type")
        }
    except Exception as e:
        logger.error(f"Error in test webhook: {e}")
        return {"error": str(e)}


# Helper functions for CrewAI workflow integration

async def _extract_customer_id_from_call(call_sid: str) -> Optional[str]:
    """
    Extract customer_id from call record using call_sid.

    Args:
        call_sid: Twilio call SID

    Returns:
        Customer ID if found, None otherwise
    """
    try:
        # Read call records to find customer_id
        call_records = await file_service.read_call_records()

        # Search for the call_sid in call records
        for record in call_records:
            if record.call_sid == call_sid:
                return record.customer_id

        logger.warning(f"Customer ID not found for call_sid: {call_sid}")
        return None

    except Exception as e:
        logger.error(f"Error extracting customer_id for call {call_sid}: {e}")
        return None


async def _trigger_crewai_workflow_async(customer_id: str, call_sid: str, context: dict):
    """
    Async wrapper to trigger CrewAI workflow without blocking webhook response.

    Args:
        customer_id: Customer identifier
        call_sid: Call SID
        context: Workflow context data
    """
    try:
        logger.info(f"Starting async CrewAI workflow: customer={customer_id}, call={call_sid}")

        # Add security validation for async execution
        if not customer_id or not call_sid:
            logger.error("Missing required parameters for CrewAI workflow")
            return

        # Validate IDs for security
        if not customer_id.replace('-', '').replace('_', '').isalnum():
            logger.error(f"Invalid customer_id format: {customer_id}")
            return

        if not call_sid.replace('-', '').replace('_', '').isalnum():
            logger.error(f"Invalid call_sid format: {call_sid}")
            return

        # Execute the workflow
        result = await crew_manager.process_call_completion(
            customer_id=customer_id,
            call_sid=call_sid,
            context=context
        )

        if result.get("success", False):
            logger.info(f"CrewAI workflow completed successfully: {result.get('execution_id', 'unknown')}")

            # Log key metrics
            if 'analysis_result' in result:
                analysis = result['analysis_result'].get('analysis', {})
                satisfaction_score = analysis.get('satisfaction_score', 'N/A')
                sentiment = analysis.get('sentiment', 'N/A')
                logger.info(f"Analysis results - Score: {satisfaction_score}, Sentiment: {sentiment}")

        else:
            error_msg = result.get("error", "Unknown error")
            logger.error(f"CrewAI workflow failed: {error_msg}")

            # Check if this is a rate limiting issue
            if "rate limit" in error_msg.lower():
                logger.warning("Rate limit encountered in CrewAI workflow")
            elif "timeout" in error_msg.lower():
                logger.warning("Timeout encountered in CrewAI workflow")

    except Exception as e:
        logger.error(f"Error in async CrewAI workflow: {e}")
        # Don't re-raise as this is running in background


@router.get("/api/v1/crewai/status")
async def get_crewai_status():
    """Get current status of CrewAI workflows"""
    try:
        status = crew_manager.get_status()
        return {
            "status": "healthy" if status["active_crews"] < status["max_concurrent_crews"] else "busy",
            "active_workflows": status["active_crews"],
            "capacity": {
                "current": status["active_crews"],
                "maximum": status["max_concurrent_crews"],
                "available": status["max_concurrent_crews"] - status["active_crews"]
            },
            "providers": status["provider_config"],
            "rate_limiters": status["rate_limiter_status"]
        }
    except Exception as e:
        logger.error(f"Error getting CrewAI status: {e}")
        return {"error": str(e)}, 500


@router.get("/api/v1/crewai/metrics")
async def get_crewai_metrics():
    """Get CrewAI execution metrics"""
    try:
        metrics = crew_manager.get_metrics()
        return {
            "execution_summary": metrics["summary"],
            "recent_executions": metrics["metrics"],
            "security_violations": metrics.get("security_violations", [])
        }
    except Exception as e:
        logger.error(f"Error getting CrewAI metrics: {e}")
        return {"error": str(e)}, 500


@router.post("/api/v1/crewai/trigger")
async def manual_trigger_crewai(customer_id: str, call_sid: str):
    """Manual trigger for CrewAI workflow (for testing/debugging)"""
    try:
        # Security validation
        if not customer_id or not call_sid:
            return {"error": "Missing customer_id or call_sid"}, 400

        if not customer_id.replace('-', '').replace('_', '').isalnum():
            return {"error": "Invalid customer_id format"}, 400

        if not call_sid.replace('-', '').replace('_', '').isalnum():
            return {"error": "Invalid call_sid format"}, 400

        # Trigger workflow
        context = {
            "manual_trigger": True,
            "triggered_at": "manual",
            "trigger_source": "api"
        }

        result = await crew_manager.process_call_completion(
            customer_id=customer_id,
            call_sid=call_sid,
            context=context
        )

        return {
            "message": "CrewAI workflow triggered",
            "result": result
        }

    except Exception as e:
        logger.error(f"Error in manual CrewAI trigger: {e}")
        return {"error": str(e)}, 500