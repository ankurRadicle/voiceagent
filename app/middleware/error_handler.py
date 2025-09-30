from fastapi import Request, HTTPException
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response
import time
import logging
from typing import Callable
import traceback
from app.utils.logging_config import log_error, log_api_request

logger = logging.getLogger(__name__)


class ErrorHandlerMiddleware(BaseHTTPMiddleware):
    """Custom error handling middleware for Voice Agent"""
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        start_time = time.time()
        
        try:
            response = await call_next(request)
            
            # Log successful requests
            process_time = time.time() - start_time
            log_api_request(
                method=request.method,
                endpoint=str(request.url.path),
                status_code=response.status_code,
                duration=process_time,
                client_ip=request.client.host if request.client else "unknown"
            )
            
            return response
            
        except RequestValidationError as e:
            # Handle Pydantic validation errors
            process_time = time.time() - start_time
            log_error(
                e, 
                "Request validation",
                endpoint=str(request.url.path),
                method=request.method,
                client_ip=request.client.host if request.client else "unknown"
            )
            
            log_api_request(
                method=request.method,
                endpoint=str(request.url.path),
                status_code=422,
                duration=process_time,
                error="Validation error"
            )
            
            return JSONResponse(
                status_code=422,
                content={
                    "error": "Validation Error",
                    "message": "Request validation failed",
                    "details": e.errors(),
                    "request_id": id(request)
                }
            )
            
        except StarletteHTTPException as e:
            # Handle HTTP exceptions
            process_time = time.time() - start_time
            
            if e.status_code >= 500:
                log_error(
                    e,
                    "HTTP exception",
                    endpoint=str(request.url.path),
                    method=request.method,
                    status_code=e.status_code
                )
            
            log_api_request(
                method=request.method,
                endpoint=str(request.url.path),
                status_code=e.status_code,
                duration=process_time,
                error=e.detail if hasattr(e, 'detail') else str(e)
            )
            
            return JSONResponse(
                status_code=e.status_code,
                content={
                    "error": "HTTP Error",
                    "message": e.detail if hasattr(e, 'detail') else "An error occurred",
                    "status_code": e.status_code,
                    "request_id": id(request)
                }
            )
            
        except Exception as e:
            # Handle unexpected errors
            process_time = time.time() - start_time
            log_error(
                e,
                "Unexpected error",
                endpoint=str(request.url.path),
                method=request.method,
                traceback=traceback.format_exc()
            )
            
            log_api_request(
                method=request.method,
                endpoint=str(request.url.path),
                status_code=500,
                duration=process_time,
                error="Internal server error"
            )
            
            # Don't expose internal errors in production
            return JSONResponse(
                status_code=500,
                content={
                    "error": "Internal Server Error",
                    "message": "An unexpected error occurred. Please try again later.",
                    "request_id": id(request),
                    # Only include detailed error info in development
                    "debug_info": {
                        "error_type": type(e).__name__,
                        "error_message": str(e)
                    } if logger.isEnabledFor(logging.DEBUG) else None
                }
            )


def create_error_handlers():
    """Create custom error handlers for specific exceptions"""
    
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        """Handle Pydantic validation errors"""
        log_error(
            exc,
            "Request validation error",
            endpoint=str(request.url.path),
            errors=exc.errors()
        )
        
        return JSONResponse(
            status_code=422,
            content={
                "error": "Validation Error",
                "message": "The request data is invalid",
                "details": exc.errors(),
                "request_id": id(request)
            }
        )
    
    async def http_exception_handler(request: Request, exc: StarletteHTTPException):
        """Handle HTTP exceptions"""
        if exc.status_code >= 500:
            log_error(
                exc,
                "HTTP exception",
                endpoint=str(request.url.path),
                status_code=exc.status_code
            )
        
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": f"HTTP {exc.status_code}",
                "message": exc.detail,
                "request_id": id(request)
            }
        )
    
    async def general_exception_handler(request: Request, exc: Exception):
        """Handle all other exceptions"""
        log_error(
            exc,
            "General exception",
            endpoint=str(request.url.path),
            traceback=traceback.format_exc()
        )
        
        return JSONResponse(
            status_code=500,
            content={
                "error": "Internal Server Error",
                "message": "An unexpected error occurred",
                "request_id": id(request)
            }
        )
    
    return {
        RequestValidationError: validation_exception_handler,
        StarletteHTTPException: http_exception_handler,
        Exception: general_exception_handler
    }


class TwilioWebhookErrorHandler:
    """Special error handler for Twilio webhooks that must return TwiML"""
    
    @staticmethod
    def handle_webhook_error(error: Exception, context: str, customer_id: str = None) -> str:
        """Handle webhook errors and return appropriate TwiML with Google TTS"""
        log_error(
            error,
            f"Twilio webhook error - {context}",
            customer_id=customer_id
        )
        
        # Return error TwiML using language support
        from app.utils.language_support import LanguageSupport
        
        error_message = LanguageSupport.get_text("technical_issue")
        voice = LanguageSupport.get_voice(voice_type="google_chirp")
        
        return f"""<?xml version="1.0" encoding="UTF-8"?>
        <Response>
            <Say voice="{voice}">{error_message}</Say>
            <Hangup/>
        </Response>"""


class RateLimitingMiddleware(BaseHTTPMiddleware):
    """Simple rate limiting middleware"""
    
    def __init__(self, app, calls_per_minute: int = 60):
        super().__init__(app)
        self.calls_per_minute = calls_per_minute
        self.client_requests = {}  # In production, use Redis
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        client_ip = request.client.host if request.client else "unknown"
        current_time = time.time()
        
        # Clean old entries (simple cleanup, in production use proper TTL)
        self.client_requests = {
            ip: requests for ip, requests in self.client_requests.items()
            if any(req_time > current_time - 60 for req_time in requests)
        }
        
        # Check rate limit
        if client_ip in self.client_requests:
            recent_requests = [
                req_time for req_time in self.client_requests[client_ip]
                if req_time > current_time - 60
            ]
            
            if len(recent_requests) >= self.calls_per_minute:
                return JSONResponse(
                    status_code=429,
                    content={
                        "error": "Rate Limit Exceeded",
                        "message": "Too many requests. Please try again later.",
                        "retry_after": 60
                    }
                )
        
        # Record this request
        if client_ip not in self.client_requests:
            self.client_requests[client_ip] = []
        self.client_requests[client_ip].append(current_time)
        
        response = await call_next(request)
        return response