"""Security monitoring and threat detection for production deployment."""

import time
import logging
import threading
import re
from typing import Dict, Any, List, Optional, Set
from datetime import datetime, timedelta
from collections import defaultdict, deque
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class SecurityThreat:
    """Security threat detection result."""
    threat_type: str
    severity: str  # critical, high, medium, low
    description: str
    source_ip: Optional[str] = None
    user_context: Optional[Dict[str, Any]] = None
    timestamp: datetime = None
    mitigation_applied: bool = False

    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.utcnow()


class SecurityMonitor:
    """Production security monitoring and threat detection."""

    def __init__(self):
        """Initialize security monitor."""
        self._lock = threading.RLock()

        # Threat detection patterns
        self.injection_patterns = [
            r'<script\b[^<]*(?:(?!<\/script>)<[^<]*)*<\/script>',  # Script injection
            r'javascript\s*:',  # JavaScript protocol
            r'\b(eval|exec|system|shell_exec|passthru)\s*\(',  # Command injection
            r'union\s+select\s+',  # SQL injection
            r'(\.\./){2,}',  # Path traversal
            r'import\s+(os|sys|subprocess|__builtin__)',  # Python imports
            r'(rm\s+-rf|del\s+/|format\s+c:)',  # Dangerous commands
        ]

        # Compiled regex patterns for performance
        self.compiled_patterns = [re.compile(pattern, re.IGNORECASE) for pattern in self.injection_patterns]

        # Security metrics
        self.threat_history = deque(maxlen=1000)
        self.blocked_ips = set()
        self.suspicious_patterns = defaultdict(int)
        self.rate_limit_violations = defaultdict(list)
        self.authentication_failures = defaultdict(list)

        # Monitoring configuration
        self.max_requests_per_minute = 60
        self.max_requests_per_hour = 1000
        self.suspicious_threshold = 5
        self.auto_block_threshold = 10

        # Whitelist patterns (legitimate content)
        self.whitelist_patterns = [
            r'^https?://[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}',  # Valid URLs
            r'^\w+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$',  # Email addresses
        ]
        self.compiled_whitelist = [re.compile(pattern) for pattern in self.whitelist_patterns]

        logger.info("SecurityMonitor initialized with threat detection")

    def analyze_request(self,
                       content: str,
                       source_ip: Optional[str] = None,
                       user_context: Optional[Dict[str, Any]] = None) -> List[SecurityThreat]:
        """
        Analyze request content for security threats.

        Args:
            content: Content to analyze
            source_ip: Source IP address
            user_context: User context information

        Returns:
            List of detected security threats
        """
        threats = []

        try:
            # Skip analysis for whitelisted content
            if self._is_whitelisted(content):
                return threats

            # Injection pattern detection
            injection_threats = self._detect_injection_patterns(content, source_ip, user_context)
            threats.extend(injection_threats)

            # Path traversal detection
            path_threats = self._detect_path_traversal(content, source_ip, user_context)
            threats.extend(path_threats)

            # Suspicious keyword detection
            keyword_threats = self._detect_suspicious_keywords(content, source_ip, user_context)
            threats.extend(keyword_threats)

            # Rate limiting analysis
            if source_ip:
                rate_threats = self._check_rate_limiting(source_ip, user_context)
                threats.extend(rate_threats)

            # Record all detected threats
            for threat in threats:
                self._record_threat(threat)

            return threats

        except Exception as e:
            logger.error(f"Error analyzing request for security threats: {e}")
            return []

    def _is_whitelisted(self, content: str) -> bool:
        """Check if content matches whitelist patterns."""
        try:
            for pattern in self.compiled_whitelist:
                if pattern.search(content):
                    return True
            return False
        except Exception:
            return False

    def _detect_injection_patterns(self,
                                  content: str,
                                  source_ip: Optional[str],
                                  user_context: Optional[Dict[str, Any]]) -> List[SecurityThreat]:
        """Detect injection attack patterns."""
        threats = []

        try:
            content_lower = content.lower()

            for i, pattern in enumerate(self.compiled_patterns):
                matches = pattern.findall(content)
                if matches:
                    threat_type = self._classify_injection_threat(i)
                    severity = self._calculate_severity(threat_type, len(matches))

                    threat = SecurityThreat(
                        threat_type=threat_type,
                        severity=severity,
                        description=f"Detected {threat_type} pattern: {matches[:3]}",  # Limit to first 3 matches
                        source_ip=source_ip,
                        user_context=user_context
                    )
                    threats.append(threat)

                    # Track suspicious patterns
                    self.suspicious_patterns[threat_type] += len(matches)

            return threats

        except Exception as e:
            logger.error(f"Error detecting injection patterns: {e}")
            return []

    def _classify_injection_threat(self, pattern_index: int) -> str:
        """Classify injection threat type based on pattern index."""
        threat_types = [
            "script_injection",
            "javascript_injection",
            "command_injection",
            "sql_injection",
            "path_traversal",
            "python_import_injection",
            "dangerous_command"
        ]
        return threat_types[min(pattern_index, len(threat_types) - 1)]

    def _calculate_severity(self, threat_type: str, match_count: int) -> str:
        """Calculate threat severity."""
        high_risk_threats = ["command_injection", "sql_injection", "python_import_injection", "dangerous_command"]
        medium_risk_threats = ["script_injection", "javascript_injection"]

        if threat_type in high_risk_threats:
            return "critical" if match_count > 2 else "high"
        elif threat_type in medium_risk_threats:
            return "high" if match_count > 2 else "medium"
        else:
            return "medium" if match_count > 2 else "low"

    def _detect_path_traversal(self,
                              content: str,
                              source_ip: Optional[str],
                              user_context: Optional[Dict[str, Any]]) -> List[SecurityThreat]:
        """Detect path traversal attempts."""
        threats = []

        try:
            # Check for path traversal patterns
            traversal_patterns = [
                '../',
                '..\\',
                '%2e%2e%2f',  # URL encoded ../
                '%2e%2e%5c',  # URL encoded ..\
                '..../',
                '....\\'
            ]

            for pattern in traversal_patterns:
                count = content.lower().count(pattern.lower())
                if count > 0:
                    threat = SecurityThreat(
                        threat_type="path_traversal",
                        severity="high" if count > 3 else "medium",
                        description=f"Path traversal pattern detected: {pattern} ({count} occurrences)",
                        source_ip=source_ip,
                        user_context=user_context
                    )
                    threats.append(threat)

            return threats

        except Exception as e:
            logger.error(f"Error detecting path traversal: {e}")
            return []

    def _detect_suspicious_keywords(self,
                                   content: str,
                                   source_ip: Optional[str],
                                   user_context: Optional[Dict[str, Any]]) -> List[SecurityThreat]:
        """Detect suspicious keywords and phrases."""
        threats = []

        try:
            content_lower = content.lower()

            # Suspicious keywords that might indicate attacks
            suspicious_keywords = [
                'password', 'passwd', 'admin', 'root', 'sudo',
                'api_key', 'secret', 'token', 'credential',
                'exploit', 'payload', 'backdoor', 'shell',
                'bypass', 'override', 'inject', 'execute'
            ]

            detected_keywords = []
            for keyword in suspicious_keywords:
                if keyword in content_lower:
                    detected_keywords.append(keyword)

            if detected_keywords:
                severity = "high" if len(detected_keywords) > 3 else "medium"
                threat = SecurityThreat(
                    threat_type="suspicious_content",
                    severity=severity,
                    description=f"Suspicious keywords detected: {detected_keywords[:5]}",  # Limit to first 5
                    source_ip=source_ip,
                    user_context=user_context
                )
                threats.append(threat)

            return threats

        except Exception as e:
            logger.error(f"Error detecting suspicious keywords: {e}")
            return []

    def _check_rate_limiting(self,
                            source_ip: str,
                            user_context: Optional[Dict[str, Any]]) -> List[SecurityThreat]:
        """Check for rate limiting violations."""
        threats = []

        try:
            current_time = datetime.utcnow()
            minute_ago = current_time - timedelta(minutes=1)
            hour_ago = current_time - timedelta(hours=1)

            # Get recent requests for this IP
            recent_requests = self.rate_limit_violations.get(source_ip, [])

            # Clean old requests
            recent_requests = [req for req in recent_requests if req > hour_ago]
            self.rate_limit_violations[source_ip] = recent_requests

            # Add current request
            recent_requests.append(current_time)

            # Check rate limits
            requests_last_minute = len([req for req in recent_requests if req > minute_ago])
            requests_last_hour = len(recent_requests)

            # Rate limit violations
            if requests_last_minute > self.max_requests_per_minute:
                threat = SecurityThreat(
                    threat_type="rate_limit_violation",
                    severity="high",
                    description=f"Too many requests per minute: {requests_last_minute}",
                    source_ip=source_ip,
                    user_context=user_context
                )
                threats.append(threat)

            if requests_last_hour > self.max_requests_per_hour:
                threat = SecurityThreat(
                    threat_type="rate_limit_violation",
                    severity="critical",
                    description=f"Too many requests per hour: {requests_last_hour}",
                    source_ip=source_ip,
                    user_context=user_context
                )
                threats.append(threat)

                # Auto-block if threshold exceeded
                if requests_last_hour > self.auto_block_threshold:
                    self._auto_block_ip(source_ip, f"Rate limit exceeded: {requests_last_hour} requests/hour")

            return threats

        except Exception as e:
            logger.error(f"Error checking rate limiting: {e}")
            return []

    def _record_threat(self, threat: SecurityThreat) -> None:
        """Record detected security threat."""
        with self._lock:
            try:
                self.threat_history.append(threat)

                # Log threat based on severity
                if threat.severity in ['critical', 'high']:
                    logger.error(f"Security threat detected: {threat.threat_type} - {threat.description}")
                else:
                    logger.warning(f"Security threat detected: {threat.threat_type} - {threat.description}")

            except Exception as e:
                logger.error(f"Error recording security threat: {e}")

    def _auto_block_ip(self, ip: str, reason: str) -> None:
        """Automatically block suspicious IP address."""
        try:
            self.blocked_ips.add(ip)
            logger.critical(f"Auto-blocked IP {ip}: {reason}")

            # In production, this would integrate with firewall/load balancer
            # For now, we just track it in memory

        except Exception as e:
            logger.error(f"Error auto-blocking IP {ip}: {e}")

    def is_ip_blocked(self, ip: str) -> bool:
        """Check if IP address is blocked."""
        return ip in self.blocked_ips

    def unblock_ip(self, ip: str) -> bool:
        """Unblock an IP address."""
        try:
            if ip in self.blocked_ips:
                self.blocked_ips.remove(ip)
                logger.info(f"Unblocked IP: {ip}")
                return True
            return False
        except Exception as e:
            logger.error(f"Error unblocking IP {ip}: {e}")
            return False

    def get_security_summary(self) -> Dict[str, Any]:
        """Get security monitoring summary."""
        with self._lock:
            try:
                current_time = datetime.utcnow()
                hour_ago = current_time - timedelta(hours=1)
                day_ago = current_time - timedelta(days=1)

                # Recent threats
                recent_threats = [t for t in self.threat_history if t.timestamp > hour_ago]
                daily_threats = [t for t in self.threat_history if t.timestamp > day_ago]

                # Threat breakdown by type
                threat_types = defaultdict(int)
                for threat in daily_threats:
                    threat_types[threat.threat_type] += 1

                # Severity breakdown
                severity_counts = defaultdict(int)
                for threat in daily_threats:
                    severity_counts[threat.severity] += 1

                return {
                    'threats': {
                        'total_detected': len(self.threat_history),
                        'last_hour': len(recent_threats),
                        'last_24_hours': len(daily_threats),
                        'by_type': dict(threat_types),
                        'by_severity': dict(severity_counts)
                    },
                    'blocked_ips': {
                        'count': len(self.blocked_ips),
                        'ips': list(self.blocked_ips)
                    },
                    'suspicious_patterns': dict(self.suspicious_patterns),
                    'rate_limiting': {
                        'tracked_ips': len(self.rate_limit_violations),
                        'violations_last_hour': len([
                            ip for ip, requests in self.rate_limit_violations.items()
                            if any(req > hour_ago for req in requests)
                        ])
                    }
                }

            except Exception as e:
                logger.error(f"Error getting security summary: {e}")
                return {"error": str(e)}

    def get_recent_threats(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Get recent security threats."""
        try:
            recent_threats = list(self.threat_history)[-limit:]
            return [
                {
                    'threat_type': t.threat_type,
                    'severity': t.severity,
                    'description': t.description,
                    'source_ip': t.source_ip,
                    'timestamp': t.timestamp.isoformat() if t.timestamp else None,
                    'mitigation_applied': t.mitigation_applied
                }
                for t in reversed(recent_threats)  # Most recent first
            ]
        except Exception as e:
            logger.error(f"Error getting recent threats: {e}")
            return []

    def cleanup_old_data(self, max_age_hours: int = 24) -> None:
        """Clean up old security monitoring data."""
        with self._lock:
            try:
                cutoff_time = datetime.utcnow() - timedelta(hours=max_age_hours)

                # Clean threat history (deque handles this automatically)
                # Clean rate limit violations
                for ip in list(self.rate_limit_violations.keys()):
                    requests = self.rate_limit_violations[ip]
                    filtered_requests = [req for req in requests if req > cutoff_time]
                    if filtered_requests:
                        self.rate_limit_violations[ip] = filtered_requests
                    else:
                        del self.rate_limit_violations[ip]

                logger.info(f"Cleaned security data older than {max_age_hours} hours")

            except Exception as e:
                logger.error(f"Error cleaning up security data: {e}")


# Global security monitor instance
security_monitor = SecurityMonitor()