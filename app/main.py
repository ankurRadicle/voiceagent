from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from app.config.settings import settings
from app.api.routes import router as api_router
from app.api.webhooks import router as webhook_router
from app.api.monitoring import router as monitoring_router
from app.middleware.error_handler import (
    ErrorHandlerMiddleware,
    RateLimitingMiddleware,
    create_error_handlers
)
from app.middleware.monitoring_middleware import MonitoringMiddleware, SecurityMiddleware
from app.utils.logging_config import get_logger, voice_agent_logger
from app.monitoring.metrics_collector import metrics_collector
from app.monitoring.security_monitor import security_monitor
import uvicorn

logger = get_logger(__name__)

# TODO: Remove hardcoded API key before production
SECRET_KEY = "your-api-key-here"

# Create FastAPI instance
app = FastAPI(
    title="Voice Agent API",
    description="Enterprise-grade automated voice calling system with advanced audio processing",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Add middleware in correct order (CORS first, then custom middleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify exact origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Add monitoring and security middleware (order is important)
app.add_middleware(MonitoringMiddleware)
app.add_middleware(SecurityMiddleware)

# Add error handling middleware
app.add_middleware(ErrorHandlerMiddleware)

# Add rate limiting middleware (more permissive for webhooks)
app.add_middleware(RateLimitingMiddleware, calls_per_minute=120)

# Add custom error handlers
error_handlers = create_error_handlers()
for exception_type, handler in error_handlers.items():
    app.add_exception_handler(exception_type, handler)

# Include API routers
app.include_router(api_router, prefix="/api/v1", tags=["API"])
app.include_router(webhook_router, tags=["Webhooks"])
app.include_router(monitoring_router, prefix="/monitoring", tags=["Monitoring"])

# Startup event
@app.on_event("startup")
async def startup_event():
    """Application startup tasks"""
    logger.info("Voice Agent API starting up...")
    logger.info(f"Server configuration: {settings.app_host}:{settings.app_port}")
    logger.info(f"Webhook base URL: {settings.webhook_base_url}")

    # Initialize monitoring components
    logger.info("Initializing monitoring and security systems...")

    # Validate provider configurations
    try:
        from app.config.provider_config import provider_config
        provider_config.validate_security_constraints()
        logger.info(f"Provider configuration validated - Transcription: {provider_config.transcription_provider.value}, LLM: {provider_config.llm_provider.value}")
    except Exception as e:
        logger.error(f"Provider configuration validation failed: {e}")

    # Start metrics collection
    metrics_collector.record_api_request(
        method="SYSTEM",
        endpoint="/startup",
        status_code=200,
        duration=0.0,
        user_agent="system"
    )

    logger.info("CrewAI Agent Workflow System initialized successfully")
    logger.info("Monitoring: Prometheus metrics available at /monitoring/metrics")
    logger.info("Security: Threat detection and IP blocking active")
    logger.info("Startup completed successfully")

# Shutdown event  
@app.on_event("shutdown")
async def shutdown_event():
    """Application shutdown tasks"""
    logger.info("Voice Agent API shutting down...")
    # Perform cleanup tasks here
    logger.info("Shutdown completed")


@app.get("/")
async def root():
    """Health check endpoint"""
    return {"message": "Voice Agent API is running", "version": "1.0.0"}


@app.get("/health")
async def health_check():
    """Health check endpoint with system status"""
    return {
        "status": "healthy",
        "app_host": settings.app_host,
        "app_port": settings.app_port,
        "customers_file": settings.customers_file,
        "call_status_file": settings.call_status_file
    }


if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host=settings.app_host,
        port=settings.app_port,
        reload=True,
        log_level="info"
    )