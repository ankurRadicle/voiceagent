"""Production metrics collection with Prometheus integration."""

import time
import logging
import threading
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
from collections import defaultdict, deque
from prometheus_client import Counter, Histogram, Gauge, CollectorRegistry, generate_latest

logger = logging.getLogger(__name__)


class MetricsCollector:
    """Production-ready metrics collector with Prometheus integration."""

    def __init__(self, registry: Optional[CollectorRegistry] = None):
        """
        Initialize metrics collector.

        Args:
            registry: Optional custom Prometheus registry
        """
        self.registry = registry or CollectorRegistry()
        self._lock = threading.RLock()

        # Prometheus metrics
        self._setup_prometheus_metrics()

        # Internal metrics storage
        self.workflow_metrics = deque(maxlen=1000)
        self.api_metrics = defaultdict(list)
        self.error_metrics = deque(maxlen=500)
        self.security_metrics = deque(maxlen=200)

        # Rate limiting metrics
        self.rate_limit_violations = defaultdict(int)
        self.provider_metrics = defaultdict(dict)

        # System metrics
        self.system_start_time = time.time()
        self.last_cleanup = time.time()

        logger.info("MetricsCollector initialized with Prometheus integration")

    def _setup_prometheus_metrics(self):
        """Setup Prometheus metrics."""
        # Workflow metrics
        self.workflow_total = Counter(
            'crewai_workflows_total',
            'Total number of CrewAI workflows executed',
            ['status', 'customer_type'],
            registry=self.registry
        )

        self.workflow_duration = Histogram(
            'crewai_workflow_duration_seconds',
            'Duration of CrewAI workflow execution',
            ['phase'],
            registry=self.registry
        )

        self.workflow_active = Gauge(
            'crewai_workflows_active',
            'Number of currently active workflows',
            registry=self.registry
        )

        # API metrics
        self.api_requests_total = Counter(
            'api_requests_total',
            'Total number of API requests',
            ['method', 'endpoint', 'status'],
            registry=self.registry
        )

        self.api_request_duration = Histogram(
            'api_request_duration_seconds',
            'Duration of API requests',
            ['method', 'endpoint'],
            registry=self.registry
        )

        # Provider metrics
        self.provider_requests_total = Counter(
            'provider_requests_total',
            'Total requests to AI providers',
            ['provider', 'operation', 'status'],
            registry=self.registry
        )

        self.provider_request_duration = Histogram(
            'provider_request_duration_seconds',
            'Duration of provider requests',
            ['provider', 'operation'],
            registry=self.registry
        )

        # Rate limiting metrics
        self.rate_limit_violations_total = Counter(
            'rate_limit_violations_total',
            'Total rate limit violations',
            ['provider', 'operation'],
            registry=self.registry
        )

        # Security metrics
        self.security_violations_total = Counter(
            'security_violations_total',
            'Total security violations',
            ['violation_type', 'severity'],
            registry=self.registry
        )

        # System metrics
        self.system_uptime = Gauge(
            'system_uptime_seconds',
            'System uptime in seconds',
            registry=self.registry
        )

        # Error metrics
        self.errors_total = Counter(
            'errors_total',
            'Total number of errors',
            ['component', 'error_type'],
            registry=self.registry
        )

    def record_workflow_start(self, execution_id: str, customer_id: str) -> None:
        """Record workflow start."""
        with self._lock:
            try:
                workflow_metric = {
                    'execution_id': execution_id,
                    'customer_id': customer_id,
                    'start_time': time.time(),
                    'timestamp': datetime.utcnow(),
                    'status': 'started'
                }

                self.workflow_metrics.append(workflow_metric)
                self.workflow_active.inc()

                logger.debug(f"Recorded workflow start: {execution_id}")

            except Exception as e:
                logger.error(f"Error recording workflow start: {e}")

    def record_workflow_completion(self,
                                  execution_id: str,
                                  success: bool,
                                  duration: float,
                                  phases_completed: List[str],
                                  error: Optional[str] = None) -> None:
        """Record workflow completion."""
        with self._lock:
            try:
                # Find and update existing metric
                for metric in reversed(self.workflow_metrics):
                    if metric.get('execution_id') == execution_id:
                        metric.update({
                            'status': 'completed' if success else 'failed',
                            'success': success,
                            'duration': duration,
                            'phases_completed': phases_completed,
                            'error': error,
                            'end_time': time.time()
                        })
                        break

                # Update Prometheus metrics
                status = 'success' if success else 'failed'
                self.workflow_total.labels(status=status, customer_type='standard').inc()
                self.workflow_duration.labels(phase='total').observe(duration)
                self.workflow_active.dec()

                # Record phase durations if available
                for phase in phases_completed:
                    self.workflow_duration.labels(phase=phase).observe(duration / len(phases_completed))

                logger.debug(f"Recorded workflow completion: {execution_id}, success: {success}")

            except Exception as e:
                logger.error(f"Error recording workflow completion: {e}")

    def record_api_request(self,
                          method: str,
                          endpoint: str,
                          status_code: int,
                          duration: float,
                          user_agent: Optional[str] = None) -> None:
        """Record API request metrics."""
        with self._lock:
            try:
                api_metric = {
                    'method': method,
                    'endpoint': endpoint,
                    'status_code': status_code,
                    'duration': duration,
                    'timestamp': datetime.utcnow(),
                    'user_agent': user_agent
                }

                self.api_metrics[endpoint].append(api_metric)

                # Keep only recent metrics per endpoint
                if len(self.api_metrics[endpoint]) > 100:
                    self.api_metrics[endpoint] = self.api_metrics[endpoint][-100:]

                # Update Prometheus metrics
                self.api_requests_total.labels(
                    method=method,
                    endpoint=endpoint,
                    status=str(status_code)
                ).inc()

                self.api_request_duration.labels(
                    method=method,
                    endpoint=endpoint
                ).observe(duration)

                logger.debug(f"Recorded API request: {method} {endpoint} -> {status_code}")

            except Exception as e:
                logger.error(f"Error recording API request: {e}")

    def record_provider_request(self,
                               provider: str,
                               operation: str,
                               success: bool,
                               duration: float,
                               error: Optional[str] = None) -> None:
        """Record AI provider request metrics."""
        with self._lock:
            try:
                provider_metric = {
                    'provider': provider,
                    'operation': operation,
                    'success': success,
                    'duration': duration,
                    'error': error,
                    'timestamp': datetime.utcnow()
                }

                # Store in provider-specific metrics
                if provider not in self.provider_metrics:
                    self.provider_metrics[provider] = {
                        'requests': deque(maxlen=200),
                        'total_requests': 0,
                        'successful_requests': 0,
                        'avg_duration': 0.0
                    }

                provider_data = self.provider_metrics[provider]
                provider_data['requests'].append(provider_metric)
                provider_data['total_requests'] += 1

                if success:
                    provider_data['successful_requests'] += 1

                # Update average duration
                recent_durations = [r['duration'] for r in provider_data['requests'] if r['duration']]
                if recent_durations:
                    provider_data['avg_duration'] = sum(recent_durations) / len(recent_durations)

                # Update Prometheus metrics
                status = 'success' if success else 'failed'
                self.provider_requests_total.labels(
                    provider=provider,
                    operation=operation,
                    status=status
                ).inc()

                self.provider_request_duration.labels(
                    provider=provider,
                    operation=operation
                ).observe(duration)

                logger.debug(f"Recorded provider request: {provider} {operation} -> {success}")

            except Exception as e:
                logger.error(f"Error recording provider request: {e}")

    def record_rate_limit_violation(self, provider: str, operation: str, details: str) -> None:
        """Record rate limit violations."""
        with self._lock:
            try:
                self.rate_limit_violations[f"{provider}_{operation}"] += 1

                # Update Prometheus metrics
                self.rate_limit_violations_total.labels(
                    provider=provider,
                    operation=operation
                ).inc()

                logger.warning(f"Rate limit violation: {provider} {operation} - {details}")

            except Exception as e:
                logger.error(f"Error recording rate limit violation: {e}")

    def record_security_violation(self,
                                 violation_type: str,
                                 severity: str,
                                 details: str,
                                 user_context: Optional[Dict[str, Any]] = None) -> None:
        """Record security violations."""
        with self._lock:
            try:
                security_metric = {
                    'violation_type': violation_type,
                    'severity': severity,
                    'details': details,
                    'user_context': user_context,
                    'timestamp': datetime.utcnow()
                }

                self.security_metrics.append(security_metric)

                # Update Prometheus metrics
                self.security_violations_total.labels(
                    violation_type=violation_type,
                    severity=severity
                ).inc()

                logger.error(f"Security violation: {violation_type} ({severity}) - {details}")

            except Exception as e:
                logger.error(f"Error recording security violation: {e}")

    def record_error(self, component: str, error_type: str, error_message: str, context: Optional[Dict] = None) -> None:
        """Record application errors."""
        with self._lock:
            try:
                error_metric = {
                    'component': component,
                    'error_type': error_type,
                    'error_message': error_message,
                    'context': context,
                    'timestamp': datetime.utcnow()
                }

                self.error_metrics.append(error_metric)

                # Update Prometheus metrics
                self.errors_total.labels(
                    component=component,
                    error_type=error_type
                ).inc()

                logger.error(f"Error recorded: {component} - {error_type}: {error_message}")

            except Exception as e:
                logger.error(f"Error recording error metric: {e}")

    def get_metrics_summary(self) -> Dict[str, Any]:
        """Get comprehensive metrics summary."""
        with self._lock:
            try:
                current_time = time.time()
                uptime = current_time - self.system_start_time

                # Workflow metrics
                workflow_count = len(self.workflow_metrics)
                successful_workflows = sum(1 for w in self.workflow_metrics if w.get('success', False))
                active_workflows = sum(1 for w in self.workflow_metrics if w.get('status') == 'started')

                # Recent performance (last hour)
                hour_ago = datetime.utcnow() - timedelta(hours=1)
                recent_workflows = [w for w in self.workflow_metrics
                                  if w.get('timestamp') and w['timestamp'] > hour_ago]

                # Provider performance
                provider_summary = {}
                for provider, data in self.provider_metrics.items():
                    provider_summary[provider] = {
                        'total_requests': data['total_requests'],
                        'success_rate': data['successful_requests'] / max(data['total_requests'], 1),
                        'avg_duration': data['avg_duration'],
                        'recent_errors': len([r for r in data['requests'] if not r['success']])
                    }

                return {
                    'system': {
                        'uptime_seconds': uptime,
                        'start_time': datetime.fromtimestamp(self.system_start_time).isoformat()
                    },
                    'workflows': {
                        'total': workflow_count,
                        'successful': successful_workflows,
                        'active': active_workflows,
                        'success_rate': successful_workflows / max(workflow_count, 1),
                        'recent_count': len(recent_workflows)
                    },
                    'providers': provider_summary,
                    'errors': {
                        'total': len(self.error_metrics),
                        'security_violations': len(self.security_metrics),
                        'rate_limit_violations': sum(self.rate_limit_violations.values())
                    },
                    'api_requests': {
                        'total_endpoints': len(self.api_metrics),
                        'total_requests': sum(len(requests) for requests in self.api_metrics.values())
                    }
                }

            except Exception as e:
                logger.error(f"Error getting metrics summary: {e}")
                return {"error": str(e)}

    def export_prometheus_metrics(self) -> str:
        """Export Prometheus metrics."""
        try:
            # Update system uptime
            self.system_uptime.set(time.time() - self.system_start_time)

            # Generate Prometheus format
            return generate_latest(self.registry)

        except Exception as e:
            logger.error(f"Error exporting Prometheus metrics: {e}")
            return ""

    def cleanup_old_metrics(self, max_age_hours: int = 24) -> None:
        """Clean up old metrics to prevent memory growth."""
        with self._lock:
            try:
                current_time = time.time()

                # Only run cleanup every hour
                if current_time - self.last_cleanup < 3600:
                    return

                cutoff_time = datetime.utcnow() - timedelta(hours=max_age_hours)

                # Clean workflow metrics
                self.workflow_metrics = deque(
                    (m for m in self.workflow_metrics
                     if m.get('timestamp') and m['timestamp'] > cutoff_time),
                    maxlen=1000
                )

                # Clean API metrics
                for endpoint in self.api_metrics:
                    self.api_metrics[endpoint] = [
                        m for m in self.api_metrics[endpoint]
                        if m.get('timestamp') and m['timestamp'] > cutoff_time
                    ]

                self.last_cleanup = current_time
                logger.info(f"Cleaned up metrics older than {max_age_hours} hours")

            except Exception as e:
                logger.error(f"Error cleaning up metrics: {e}")


# Global metrics collector instance
metrics_collector = MetricsCollector()