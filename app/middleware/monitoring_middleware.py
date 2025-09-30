"""Monitoring and security middleware for request tracking."""

import time
import logging
from typing import Callable
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from app.monitoring.metrics_collector import metrics_collector
from app.monitoring.security_monitor import security_monitor

logger = logging.getLogger(__name__)


class MonitoringMiddleware(BaseHTTPMiddleware):
    """Middleware for collecting metrics and monitoring requests."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Process request with monitoring."""
        start_time = time.time()

        # Extract request information
        method = request.method
        path = request.url.path
        client_ip = request.client.host if request.client else "unknown"
        user_agent = request.headers.get("user-agent", "")

        try:
            # Security analysis for POST requests with body content
            if method == "POST" and hasattr(request, '_body'):
                try:
                    # Get request body for security analysis
                    body = await request.body()
                    if body:
                        body_str = body.decode('utf-8', errors='ignore')[:10000]  # Limit to 10KB

                        # Analyze for security threats
                        threats = security_monitor.analyze_request(
                            content=body_str,
                            source_ip=client_ip,
                            user_context={
                                "method": method,
                                "path": path,
                                "user_agent": user_agent
                            }
                        )

                        # Block request if critical threats detected
                        for threat in threats:
                            if threat.severity == "critical":
                                logger.error(f"Blocking request due to critical threat: {threat.description}")
                                return Response(
                                    content="Request blocked due to security violation",
                                    status_code=403
                                )

                except Exception as e:
                    logger.error(f"Error in security analysis: {e}")
                    # Continue processing if security analysis fails

            # Check if IP is blocked
            if security_monitor.is_ip_blocked(client_ip):
                logger.warning(f"Blocked request from IP: {client_ip}")
                return Response(
                    content="Access denied",
                    status_code=403
                )

            # Process request
            response = await call_next(request)

            # Calculate request duration
            duration = time.time() - start_time

            # Record metrics
            metrics_collector.record_api_request(
                method=method,
                endpoint=path,
                status_code=response.status_code,
                duration=duration,
                user_agent=user_agent
            )

            # Log slow requests
            if duration > 5.0:  # Log requests taking more than 5 seconds
                logger.warning(f"Slow request: {method} {path} - {duration:.2f}s")

            return response

        except Exception as e:
            # Record error
            duration = time.time() - start_time
            metrics_collector.record_error(
                component="middleware",
                error_type="request_processing",
                error_message=str(e),
                context={
                    "method": method,
                    "path": path,
                    "client_ip": client_ip,
                    "duration": duration
                }
            )

            logger.error(f"Error in monitoring middleware: {e}")

            # Return error response
            return Response(
                content="Internal server error",
                status_code=500
            )


class SecurityMiddleware(BaseHTTPMiddleware):
    """Middleware for security headers and additional protection."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Add security headers and protection."""

        try:
            # Process request
            response = await call_next(request)

            # Add security headers
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers["X-Frame-Options"] = "DENY"
            response.headers["X-XSS-Protection"] = "1; mode=block"
            response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; "
                "script-src 'self'; "
                "style-src 'self' 'unsafe-inline'; "
                "img-src 'self' data:; "
                "connect-src 'self'"
            )

            # Add server identification (optional, can be removed for security)
            response.headers["Server"] = "VoiceAgent/1.0"

            return response

        except Exception as e:
            logger.error(f"Error in security middleware: {e}")
            # Return the response without security headers if middleware fails
            return await call_next(request)