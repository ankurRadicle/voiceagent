from twilio.rest import Client
from twilio.twiml.voice_response import VoiceResponse
from twilio.base.exceptions import TwilioException
from typing import Optional, Dict, Any, List
from datetime import datetime
import logging
from app.config.settings import settings
from app.models.customer import Customer
from app.models.call_status import CallRecord, CallStatus, CallRecordCreate
from app.services.file_service import file_service
from app.utils.language_support import LanguageSupport

logger = logging.getLogger(__name__)


class TwilioService:
    def __init__(self):
        self.client = Client(
            settings.twilio_account_sid,
            settings.twilio_auth_token
        )
        self.from_phone = settings.twilio_phone_number
        self.webhook_base_url = settings.webhook_base_url

    async def initiate_call(self, customer: Customer) -> Optional[str]:
        """Initiate a call to a customer and return call SID"""
        try:
            # Create the webhook URL for handling the call
            status_callback_url = f"{self.webhook_base_url}/webhook/call-status"
            voice_url = f"{self.webhook_base_url}/webhook/voice/{customer.id}"
            
            # Make the call
            call = self.client.calls.create(
                to=customer.phone_number,
                from_=self.from_phone,
                url=voice_url,
                status_callback=status_callback_url,
                status_callback_event=['initiated', 'ringing', 'answered', 'completed'],
                record=False,  # We'll handle recording per question
                timeout=30,    # Ring timeout
                method='POST'
            )
            
            # Create call record
            call_record = CallRecord(
                customer_id=customer.id,
                customer_name=customer.name,
                phone_number=customer.phone_number,
                call_status=CallStatus.INITIATED,
                total_questions=len(customer.questions),
                call_sid=call.sid,
                started_at=datetime.now(),
                attempt_number=customer.attempts + 1
            )
            
            # Save call record
            await file_service.add_call_record(call_record)
            
            # Update customer attempts
            await file_service.update_customer_attempts(customer.id)
            
            logger.info(f"Call initiated for customer {customer.id}: {call.sid}")
            return call.sid
            
        except TwilioException as e:
            logger.error(f"Twilio error initiating call for {customer.id}: {e}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error initiating call for {customer.id}: {e}")
            return None

    def generate_greeting_twiml(self, customer: Customer) -> str:
        """Generate TwiML for initial greeting using Google TTS"""
        response = VoiceResponse()
        
        # Get localized greeting text
        greeting = LanguageSupport.get_text(
            "greeting",
            name=customer.name,
            question_count=len(customer.questions)
        )
        
        # Get appropriate voice for the language
        voice = LanguageSupport.get_voice(voice_type="google_chirp")
        
        # Use Google Text-to-Speech
        say = response.say(greeting)
        say.voice = voice
        
        # Gather input to confirm participation
        gather = response.gather(
            num_digits=1,
            timeout=10,
            action=f"{self.webhook_base_url}/webhook/start-questions/{customer.id}",
            method='POST'
        )
        
        # If no input, assume they want to continue
        response.redirect(f"{self.webhook_base_url}/webhook/start-questions/{customer.id}")
        
        return str(response)

    def generate_question_twiml(self, customer: Customer, question_index: int) -> str:
        """Generate TwiML for asking a specific question using Google TTS"""
        response = VoiceResponse()
        
        if question_index >= len(customer.questions):
            # All questions completed
            return self.generate_completion_twiml(customer)
        
        question = customer.questions[question_index]
        question_number = question_index + 1
        
        # Get localized question intro text
        intro = LanguageSupport.get_text(
            "question_intro",
            question_number=question_number,
            total_questions=len(customer.questions),
            question=question
        )
        
        # Get appropriate voice for the language
        voice = LanguageSupport.get_voice(voice_type="google_chirp")
        
        # Use Google Text-to-Speech
        say = response.say(intro)
        say.voice = voice
        
        # Record the response
        response.record(
            timeout=settings.recording_timeout,
            max_length=settings.max_recording_duration,
            play_beep=True,
            action=f"{self.webhook_base_url}/webhook/process-response/{customer.id}/{question_index}",
            method='POST',
            recording_status_callback=f"{self.webhook_base_url}/webhook/recording-status",
            recording_status_callback_method='POST'
        )
        
        return str(response)

    def generate_completion_twiml(self, customer: Customer) -> str:
        """Generate TwiML for call completion using Google TTS"""
        response = VoiceResponse()
        
        # Get localized completion message
        completion_message = LanguageSupport.get_text(
            "completion",
            name=customer.name
        )
        
        # Get appropriate voice for the language
        voice = LanguageSupport.get_voice(voice_type="google_chirp")
        
        # Use Google Text-to-Speech
        say = response.say(completion_message)
        say.voice = voice
        
        response.hangup()
        
        return str(response)

    def generate_error_twiml(self, error_type: str = "error") -> str:
        """Generate TwiML for error situations using Google TTS"""
        response = VoiceResponse()
        
        # Get localized error message
        error_message = LanguageSupport.get_text(error_type)
        
        # Get appropriate voice for the language
        voice = LanguageSupport.get_voice(voice_type="google_chirp")
        
        # Use Google Text-to-Speech
        say = response.say(error_message)
        say.voice = voice
        
        response.hangup()
        return str(response)

    async def handle_call_status_update(self, call_sid: str, call_status: str, call_duration: Optional[str] = None) -> bool:
        """Handle call status updates from Twilio"""
        try:
            # Find the call record
            call_records = await file_service.read_call_records()
            call_record = None
            
            for record in call_records:
                if record.call_sid == call_sid:
                    call_record = record
                    break
            
            if not call_record:
                logger.warning(f"Call record not found for call_sid: {call_sid}")
                return False
            
            # Map Twilio status to our enum
            status_mapping = {
                'queued': CallStatus.INITIATED,
                'ringing': CallStatus.RINGING,
                'in-progress': CallStatus.ANSWERED,
                'completed': CallStatus.COMPLETED,
                'busy': CallStatus.BUSY,
                'no-answer': CallStatus.NO_ANSWER,
                'failed': CallStatus.FAILED,
                'cancelled': CallStatus.CANCELLED
            }
            
            new_status = status_mapping.get(call_status.lower(), CallStatus.FAILED)
            
            # Prepare updates
            updates = {
                'call_status': new_status
            }
            
            if call_duration:
                updates['call_duration'] = int(call_duration)
            
            if new_status in [CallStatus.COMPLETED, CallStatus.FAILED, CallStatus.NO_ANSWER, CallStatus.BUSY, CallStatus.CANCELLED]:
                updates['completed_at'] = datetime.now()
                
                # If call completed successfully, remove customer from pending list
                if new_status == CallStatus.COMPLETED:
                    await file_service.remove_customer(call_record.customer_id)
            
            # Update the call record
            success = await file_service.update_call_record(
                call_record.customer_id,
                call_sid,
                updates
            )
            
            logger.info(f"Updated call status for {call_sid}: {call_status}")
            return success
            
        except Exception as e:
            logger.error(f"Error handling call status update: {e}")
            return False

    async def handle_recording_completion(self, customer_id: str, question_index: int, 
                                        recording_url: str, recording_sid: str) -> bool:
        """Handle recording completion and update call record"""
        try:
            # Find the active call record for this customer
            call_records = await file_service.read_call_records()
            call_record = None
            
            for record in call_records:
                if (record.customer_id == customer_id and 
                    record.call_status in [CallStatus.ANSWERED, CallStatus.RINGING]):
                    call_record = record
                    break
            
            if not call_record:
                logger.warning(f"Active call record not found for customer: {customer_id}")
                return False
            
            # Update call record with recording info
            audio_filename = f"{customer_id}_q{question_index}_{recording_sid}.wav"
            audio_files = call_record.audio_files.copy()
            audio_files.append(audio_filename)
            
            updates = {
                'responses_recorded': call_record.responses_recorded + 1,
                'audio_files': audio_files
            }
            
            success = await file_service.update_call_record(
                customer_id,
                call_record.call_sid,
                updates
            )
            
            if success:
                logger.info(f"Recording processed for customer {customer_id}, question {question_index}")
            
            return success
            
        except Exception as e:
            logger.error(f"Error handling recording completion: {e}")
            return False

    async def get_call_info(self, call_sid: str) -> Optional[Dict[str, Any]]:
        """Get call information from Twilio"""
        try:
            call = self.client.calls(call_sid).fetch()
            return {
                'sid': call.sid,
                'status': call.status,
                'duration': call.duration,
                'start_time': call.start_time,
                'end_time': call.end_time,
                'from_': call.from_,
                'to': call.to,
                'price': call.price,
                'direction': call.direction
            }
        except TwilioException as e:
            logger.error(f"Error fetching call info for {call_sid}: {e}")
            return None

    def validate_webhook_signature(self, signature: str, url: str, params: Dict[str, Any]) -> bool:
        """Validate that the webhook request is from Twilio"""
        try:
            from twilio.request_validator import RequestValidator
            validator = RequestValidator(settings.twilio_auth_token)
            return validator.validate(url, params, signature)
        except Exception as e:
            logger.error(f"Error validating webhook signature: {e}")
            return False

    async def bulk_call_customers(self, max_calls: int = 10) -> Dict[str, Any]:
        """Initiate calls to multiple high-priority customers"""
        try:
            customers = await file_service.get_high_priority_customers()
            
            if not customers:
                return {
                    'success': True,
                    'message': 'No customers available for calling',
                    'calls_initiated': 0,
                    'failed_calls': 0
                }
            
            # Limit the number of concurrent calls
            customers_to_call = customers[:max_calls]
            calls_initiated = 0
            failed_calls = 0
            call_sids = []
            
            for customer in customers_to_call:
                call_sid = await self.initiate_call(customer)
                if call_sid:
                    calls_initiated += 1
                    call_sids.append(call_sid)
                else:
                    failed_calls += 1
            
            return {
                'success': True,
                'message': f'Bulk calling completed',
                'calls_initiated': calls_initiated,
                'failed_calls': failed_calls,
                'call_sids': call_sids,
                'total_customers_processed': len(customers_to_call)
            }
            
        except Exception as e:
            logger.error(f"Error in bulk calling: {e}")
            return {
                'success': False,
                'message': f'Error in bulk calling: {str(e)}',
                'calls_initiated': 0,
                'failed_calls': 0
            }


# Global instance
twilio_service = TwilioService()