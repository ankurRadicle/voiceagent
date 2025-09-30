from pydantic import BaseModel, Field
from datetime import datetime
from enum import Enum
from typing import Optional, List


class CallStatus(str, Enum):
    INITIATED = "initiated"
    RINGING = "ringing"
    ANSWERED = "answered"
    NO_ANSWER = "no_answer"
    BUSY = "busy"
    FAILED = "failed"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class CallRecord(BaseModel):
    customer_id: str
    customer_name: str
    phone_number: str
    call_status: CallStatus
    call_duration: Optional[int] = Field(None, description="Call duration in seconds")
    responses_recorded: int = Field(default=0, ge=0)
    total_questions: int = Field(default=0, ge=0)
    audio_files: List[str] = Field(default_factory=list)
    call_sid: Optional[str] = None
    started_at: datetime
    completed_at: Optional[datetime] = None
    notes: Optional[str] = None
    error_message: Optional[str] = None
    attempt_number: int = Field(default=1, ge=1)
    
    @property
    def is_successful(self) -> bool:
        """Check if the call was completed successfully"""
        return self.call_status == CallStatus.COMPLETED
    
    @property
    def completion_rate(self) -> float:
        """Calculate the percentage of questions answered"""
        if self.total_questions == 0:
            return 0.0
        return (self.responses_recorded / self.total_questions) * 100


class CallRecordCreate(BaseModel):
    customer_id: str
    customer_name: str
    phone_number: str
    total_questions: int = Field(ge=0)
    call_sid: Optional[str] = None
    attempt_number: int = Field(default=1, ge=1)
    notes: Optional[str] = None


class CallRecordUpdate(BaseModel):
    call_status: Optional[CallStatus] = None
    call_duration: Optional[int] = Field(None, ge=0)
    responses_recorded: Optional[int] = Field(None, ge=0)
    audio_files: Optional[List[str]] = None
    completed_at: Optional[datetime] = None
    notes: Optional[str] = None
    error_message: Optional[str] = None


class CallSummary(BaseModel):
    total_calls: int
    successful_calls: int
    failed_calls: int
    pending_calls: int
    average_duration: Optional[float] = None
    average_completion_rate: float
    success_rate: float