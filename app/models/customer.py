from pydantic import BaseModel, Field, validator
from typing import Optional, List
from datetime import datetime
import re


class Customer(BaseModel):
    id: str
    name: str
    phone_number: str
    email: Optional[str] = None
    questions: List[str]
    priority: int = Field(default=1, ge=1, le=5, description="Priority level 1-5, 1 being highest")
    created_at: datetime
    attempts: int = Field(default=0, ge=0)
    max_attempts: int = Field(default=3, ge=1)
    notes: Optional[str] = None
    
    @validator('phone_number')
    def validate_phone_number(cls, v):
        # Remove all non-digit characters
        phone_digits = re.sub(r'[^\d]', '', v)
        
        # Check if it's a valid US phone number (10 or 11 digits)
        if len(phone_digits) == 10:
            # Add +1 for US numbers
            return f"+1{phone_digits}"
        elif len(phone_digits) == 11 and phone_digits.startswith('1'):
            return f"+{phone_digits}"
        else:
            raise ValueError('Phone number must be a valid US number')
    
    @validator('email')
    def validate_email(cls, v):
        if v is not None:
            email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
            if not re.match(email_pattern, v):
                raise ValueError('Invalid email format')
        return v
    
    @validator('questions')
    def validate_questions(cls, v):
        if not v or len(v) == 0:
            raise ValueError('At least one question is required')
        return v
    
    def can_attempt_call(self) -> bool:
        """Check if customer can be called (hasn't exceeded max attempts)"""
        return self.attempts < self.max_attempts
    
    def increment_attempts(self) -> None:
        """Increment the number of call attempts"""
        self.attempts += 1


class CustomerCreate(BaseModel):
    name: str
    phone_number: str
    email: Optional[str] = None
    questions: List[str]
    priority: int = Field(default=1, ge=1, le=5)
    max_attempts: int = Field(default=3, ge=1)
    notes: Optional[str] = None


class CustomerUpdate(BaseModel):
    name: Optional[str] = None
    phone_number: Optional[str] = None
    email: Optional[str] = None
    questions: Optional[List[str]] = None
    priority: Optional[int] = Field(None, ge=1, le=5)
    max_attempts: Optional[int] = Field(None, ge=1)
    notes: Optional[str] = None