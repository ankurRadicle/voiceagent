"""Monitoring and metrics API endpoints."""

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import PlainTextResponse
import logging

from app.monitoring.metrics_collector import metrics_collector
from app.monitoring.security_monitor import security_monitor

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/metrics")
async def prometheus_metrics():
    """Prometheus metrics endpoint."""
    try:
        metrics_data = metrics_collector.export_prometheus_metrics()
        return PlainTextResponse(
            content=metrics_data,
            media_type="text/plain; version=0.0.4; charset=utf-8"
        )
    except Exception as e:
        logger.error(f"Error exporting Prometheus metrics: {e}")
        raise HTTPException(status_code=500, detail="Failed to export metrics")


@router.get("/health/detailed")
async def detailed_health_check():
    """Detailed health check with metrics."""
    try:
        metrics_summary = metrics_collector.get_metrics_summary()
        security_summary = security_monitor.get_security_summary()

        # Calculate overall health status
        health_status = "healthy"
        issues = []

        # Check for high error rates
        if metrics_summary.get("workflows", {}).get("success_rate", 1.0) < 0.8:
            health_status = "degraded"
            issues.append("Low workflow success rate")

        # Check for recent security threats
        recent_threats = security_summary.get("threats", {}).get("last_hour", 0)
        if recent_threats > 10:
            health_status = "warning" if health_status == "healthy" else health_status
            issues.append(f"High security threats in last hour: {recent_threats}")

        # Check for blocked IPs
        blocked_ips_count = security_summary.get("blocked_ips", {}).get("count", 0)
        if blocked_ips_count > 0:
            issues.append(f"Blocked IPs: {blocked_ips_count}")

        return {
            "status": health_status,
            "timestamp": metrics_summary.get("system", {}).get("start_time"),
            "uptime_seconds": metrics_summary.get("system", {}).get("uptime_seconds"),
            "issues": issues,
            "metrics": metrics_summary,
            "security": security_summary
        }

    except Exception as e:
        logger.error(f"Error in detailed health check: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/monitoring/metrics/summary")
async def get_metrics_summary():
    """Get application metrics summary."""
    try:
        return metrics_collector.get_metrics_summary()
    except Exception as e:
        logger.error(f"Error getting metrics summary: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/monitoring/security/summary")
async def get_security_summary():
    """Get security monitoring summary."""
    try:
        return security_monitor.get_security_summary()
    except Exception as e:
        logger.error(f"Error getting security summary: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/monitoring/security/threats")
async def get_recent_threats(limit: int = 50):
    """Get recent security threats."""
    try:
        if limit > 200:
            raise HTTPException(status_code=400, detail="Limit cannot exceed 200")

        threats = security_monitor.get_recent_threats(limit)
        return {
            "threats": threats,
            "count": len(threats)
        }
    except Exception as e:
        logger.error(f"Error getting recent threats: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/monitoring/security/unblock/{ip}")
async def unblock_ip(ip: str):
    """Unblock an IP address."""
    try:
        # Basic IP validation
        import ipaddress
        try:
            ipaddress.ip_address(ip)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid IP address format")

        success = security_monitor.unblock_ip(ip)
        return {
            "success": success,
            "message": f"IP {ip} {'unblocked' if success else 'was not blocked'}"
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error unblocking IP {ip}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/monitoring/system/status")
async def get_system_status():
    """Get system status and resource usage."""
    try:
        import psutil
        import os

        # Get system metrics
        cpu_percent = psutil.cpu_percent(interval=1)
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage('/')

        # Get process metrics
        process = psutil.Process(os.getpid())
        process_memory = process.memory_info()

        metrics_summary = metrics_collector.get_metrics_summary()

        return {
            "system": {
                "cpu_percent": cpu_percent,
                "memory": {
                    "total": memory.total,
                    "available": memory.available,
                    "percent": memory.percent,
                    "used": memory.used
                },
                "disk": {
                    "total": disk.total,
                    "free": disk.free,
                    "used": disk.used,
                    "percent": (disk.used / disk.total) * 100
                }
            },
            "process": {
                "memory_rss": process_memory.rss,
                "memory_vms": process_memory.vms,
                "cpu_percent": process.cpu_percent(),
                "num_threads": process.num_threads(),
                "open_files": len(process.open_files()),
                "connections": len(process.connections())
            },
            "application": {
                "uptime_seconds": metrics_summary.get("system", {}).get("uptime_seconds", 0),
                "active_workflows": metrics_summary.get("workflows", {}).get("active", 0),
                "total_workflows": metrics_summary.get("workflows", {}).get("total", 0)
            }
        }

    except ImportError:
        # psutil not available, return basic info
        metrics_summary = metrics_collector.get_metrics_summary()
        return {
            "system": "Resource monitoring not available (psutil not installed)",
            "application": {
                "uptime_seconds": metrics_summary.get("system", {}).get("uptime_seconds", 0),
                "active_workflows": metrics_summary.get("workflows", {}).get("active", 0),
                "total_workflows": metrics_summary.get("workflows", {}).get("total", 0)
            }
        }
    except Exception as e:
        logger.error(f"Error getting system status: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/monitoring/cleanup")
async def cleanup_metrics():
    """Clean up old monitoring data."""
    try:
        metrics_collector.cleanup_old_metrics()
        security_monitor.cleanup_old_data()

        return {
            "success": True,
            "message": "Monitoring data cleaned up successfully"
        }
    except Exception as e:
        logger.error(f"Error cleaning up monitoring data: {e}")
        raise HTTPException(status_code=500, detail=str(e))