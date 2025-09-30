import logging
import logging.handlers
import sys
from pathlib import Path
from datetime import datetime
from typing import Optional
import json


class JSONFormatter(logging.Formatter):
    """Custom JSON formatter for structured logging"""
    
    def format(self, record):
        log_entry = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno
        }
        
        # Add exception info if present
        if record.exc_info:
            log_entry["exception"] = self.formatException(record.exc_info)
        
        # Add extra fields
        for key, value in record.__dict__.items():
            if key not in ["name", "msg", "args", "levelname", "levelno", "pathname", 
                          "filename", "module", "exc_info", "exc_text", "stack_info",
                          "lineno", "funcName", "created", "msecs", "relativeCreated",
                          "thread", "threadName", "processName", "process", "message"]:
                log_entry[key] = value
        
        return json.dumps(log_entry)


class VoiceAgentLogger:
    """Centralized logging configuration for Voice Agent"""
    
    def __init__(self, log_level: str = "INFO", log_dir: str = "logs"):
        self.log_level = getattr(logging, log_level.upper(), logging.INFO)
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(exist_ok=True)
        
        self.setup_logging()
    
    def setup_logging(self):
        """Configure logging with multiple handlers"""
        
        # Create root logger
        root_logger = logging.getLogger()
        root_logger.setLevel(self.log_level)
        
        # Clear any existing handlers
        root_logger.handlers.clear()
        
        # Console handler with colored output
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(self.log_level)
        console_formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        console_handler.setFormatter(console_formatter)
        root_logger.addHandler(console_handler)
        
        # Main application log file (JSON format)
        app_handler = logging.handlers.RotatingFileHandler(
            self.log_dir / "voice_agent.log",
            maxBytes=10*1024*1024,  # 10MB
            backupCount=5
        )
        app_handler.setLevel(logging.INFO)
        app_handler.setFormatter(JSONFormatter())
        root_logger.addHandler(app_handler)
        
        # Error log file
        error_handler = logging.handlers.RotatingFileHandler(
            self.log_dir / "errors.log",
            maxBytes=10*1024*1024,  # 10MB
            backupCount=5
        )
        error_handler.setLevel(logging.ERROR)
        error_handler.setFormatter(JSONFormatter())
        root_logger.addHandler(error_handler)
        
        # Call activity log
        call_handler = logging.handlers.RotatingFileHandler(
            self.log_dir / "calls.log",
            maxBytes=50*1024*1024,  # 50MB
            backupCount=10
        )
        call_handler.setLevel(logging.INFO)
        call_handler.setFormatter(JSONFormatter())
        
        # Create call-specific logger
        call_logger = logging.getLogger("voice_agent.calls")
        call_logger.addHandler(call_handler)
        
        # Audio processing log
        audio_handler = logging.handlers.RotatingFileHandler(
            self.log_dir / "audio.log",
            maxBytes=20*1024*1024,  # 20MB
            backupCount=5
        )
        audio_handler.setLevel(logging.INFO)
        audio_handler.setFormatter(JSONFormatter())
        
        # Create audio-specific logger
        audio_logger = logging.getLogger("voice_agent.audio")
        audio_logger.addHandler(audio_handler)
        
        # Twilio webhook log
        webhook_handler = logging.handlers.RotatingFileHandler(
            self.log_dir / "webhooks.log",
            maxBytes=20*1024*1024,  # 20MB
            backupCount=5
        )
        webhook_handler.setLevel(logging.INFO)
        webhook_handler.setFormatter(JSONFormatter())
        
        # Create webhook-specific logger
        webhook_logger = logging.getLogger("voice_agent.webhooks")
        webhook_logger.addHandler(webhook_handler)


def get_logger(name: str) -> logging.Logger:
    """Get a logger with the specified name"""
    return logging.getLogger(name)


def log_call_event(event_type: str, customer_id: str, call_sid: Optional[str] = None, **kwargs):
    """Log call-related events with structured data"""
    logger = get_logger("voice_agent.calls")
    logger.info(
        f"Call {event_type}",
        extra={
            "event_type": event_type,
            "customer_id": customer_id,
            "call_sid": call_sid,
            **kwargs
        }
    )


def log_audio_event(event_type: str, filename: str, **kwargs):
    """Log audio processing events with structured data"""
    logger = get_logger("voice_agent.audio")
    logger.info(
        f"Audio {event_type}",
        extra={
            "event_type": event_type,
            "filename": filename,
            **kwargs
        }
    )


def log_webhook_event(event_type: str, endpoint: str, **kwargs):
    """Log webhook events with structured data"""
    logger = get_logger("voice_agent.webhooks")
    logger.info(
        f"Webhook {event_type}",
        extra={
            "event_type": event_type,
            "endpoint": endpoint,
            **kwargs
        }
    )


def log_api_request(method: str, endpoint: str, status_code: int, duration: float, **kwargs):
    """Log API request events"""
    logger = get_logger("voice_agent.api")
    logger.info(
        f"API {method} {endpoint}",
        extra={
            "method": method,
            "endpoint": endpoint,
            "status_code": status_code,
            "duration_ms": round(duration * 1000, 2),
            **kwargs
        }
    )


def log_error(error: Exception, context: str, **kwargs):
    """Log errors with context and structured data"""
    logger = get_logger("voice_agent.errors")
    logger.error(
        f"Error in {context}: {str(error)}",
        extra={
            "context": context,
            "error_type": type(error).__name__,
            "error_message": str(error),
            **kwargs
        },
        exc_info=True
    )


# Initialize logging when module is imported
voice_agent_logger = VoiceAgentLogger()