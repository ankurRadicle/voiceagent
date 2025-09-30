# CrewAI Agent Workflow Implementation

This document describes the production-ready CrewAI implementation for automated post-call processing with comprehensive security, rate limiting, and monitoring.

## Overview

The system implements a secure, scalable CrewAI workflow that automatically processes completed calls by:
1. Transcribing audio recordings using configurable AI providers
2. Analyzing customer satisfaction from transcriptions
3. Storing results securely with comprehensive validation

## Architecture

### Core Components

```
app/
├── agents/                    # CrewAI agents with security controls
│   ├── transcription_agent.py   # Audio transcription agent
│   ├── satisfaction_agent.py    # Satisfaction analysis agent
│   └── crew_manager.py          # Secure workflow orchestration
├── tasks/                     # CrewAI tasks with error handling
│   ├── transcription_task.py    # Transcription task definitions
│   └── analysis_task.py         # Analysis task definitions
├── tools/                     # Secure tools for agents
│   ├── file_tools.py           # File operations with path validation
│   └── api_tools.py           # AI provider API tools
├── providers/                 # AI provider integrations
│   ├── base_provider.py        # Secure base provider interface
│   ├── openai_provider.py      # OpenAI integration
│   ├── novita_provider.py      # Novita.ai integration
│   └── rate_limiter.py         # Rate limiting implementation
├── monitoring/                # Production monitoring
│   ├── metrics_collector.py    # Prometheus metrics
│   └── security_monitor.py     # Security threat detection
└── config/
    └── provider_config.py      # Provider configuration management
```

## Security Features

### 1. Input Validation & Sanitization
- **File Path Validation**: All file operations restricted to `/var/projects/radicle/voiceagent/data/`
- **ID Format Validation**: Customer IDs and Call SIDs validated against alphanumeric pattern
- **Content Sanitization**: Text content cleaned to prevent injection attacks
- **Size Limits**: File size (50MB) and text length (100KB) limits enforced

### 2. Injection Protection
- **Pattern Detection**: Regex patterns detect common injection attempts
- **Command Injection**: Prevents execution of system commands
- **Path Traversal**: Blocks directory traversal attempts (`../`, `..\\`)
- **Script Injection**: Detects and blocks JavaScript/HTML injection

### 3. Rate Limiting
- **Provider-Specific Limits**: Configurable per-provider rate limits
- **Multiple Time Windows**: Per-minute, per-hour, and per-day limits
- **Token Bucket Algorithm**: Burst protection with token refill
- **Graceful Degradation**: Proper error handling when limits exceeded

### 4. Access Control
- **Agent Restrictions**: Agents limited to specific tools and operations
- **File Access Boundaries**: Strict directory access controls
- **API Key Management**: Secure storage and validation of API keys
- **IP Blocking**: Automatic blocking of malicious IPs

## Production Concerns

### 1. Monitoring & Metrics
- **Prometheus Integration**: Full metrics export for monitoring systems
- **Performance Tracking**: Request duration, success rates, error counts
- **Security Monitoring**: Threat detection and security violation tracking
- **Resource Monitoring**: System resource usage and capacity tracking

### 2. Error Handling
- **Comprehensive Logging**: Structured logging with security event tracking
- **Graceful Failures**: Proper error responses without system crashes
- **Retry Logic**: Configurable retry with exponential backoff
- **Timeout Protection**: Request and processing timeouts

### 3. Configuration Management
- **Environment Variables**: Secure configuration through environment
- **Provider Flexibility**: Easy switching between AI providers
- **Validation**: Configuration validation at startup
- **Hot Reloading**: Configuration updates without restart (where safe)

## Configuration

### Environment Variables

```bash
# Provider Selection
TRANSCRIPTION_PROVIDER=novita  # openai|novita|azure|google
LLM_PROVIDER=novita           # openai|novita|anthropic|azure

# API Keys (only required for selected providers)
OPENAI_API_KEY=your_openai_key
NOVITA_API_KEY=your_novita_key
ANTHROPIC_API_KEY=your_anthropic_key

# Security Settings
MAX_FILE_SIZE_MB=50
MAX_AUDIO_DURATION_MINUTES=30
ALLOWED_FILE_EXTENSIONS=".wav,.mp3,.m4a,.flac"

# Rate Limiting
ENABLE_RATE_LIMITING=true
TRANSCRIPTION_RATE_LIMIT=30
ANALYSIS_RATE_LIMIT=20

# Timeouts
API_TIMEOUT_SECONDS=60
TRANSCRIPTION_TIMEOUT_SECONDS=120
ANALYSIS_TIMEOUT_SECONDS=60

# Monitoring
ENABLE_METRICS=true
LOG_API_CALLS=false  # Set to true for debugging only
```

### Model Configuration

```bash
# OpenAI Models
OPENAI_WHISPER_MODEL=whisper-1
OPENAI_CHAT_MODEL=gpt-4-turbo-preview

# Novita.ai Models
NOVITA_WHISPER_MODEL=whisper-large-v3
NOVITA_LLM_MODEL=meta-llama/llama-3.1-8b-instruct

# Azure Configuration
AZURE_SPEECH_REGION=eastus
AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com/
```

## API Endpoints

### Workflow Management
- `GET /api/v1/crewai/status` - Get workflow system status
- `GET /api/v1/crewai/metrics` - Get execution metrics
- `POST /api/v1/crewai/trigger` - Manual workflow trigger (testing)

### Monitoring
- `GET /monitoring/metrics` - Prometheus metrics endpoint
- `GET /monitoring/health/detailed` - Detailed health check
- `GET /monitoring/security/summary` - Security monitoring summary
- `GET /monitoring/security/threats` - Recent security threats
- `POST /monitoring/security/unblock/{ip}` - Unblock IP address

### System Status
- `GET /monitoring/system/status` - System resource status
- `POST /monitoring/cleanup` - Clean up old monitoring data

## Workflow Process

### 1. Trigger
When a call completes (`POST /webhook/call-status` with status="completed"):
- Webhook extracts `customer_id` from call record
- Validates call duration > 0
- Triggers async CrewAI workflow

### 2. Transcription Phase
- **Agent**: TranscriptionAgent with restricted file access
- **Security**: File path validation, size limits, format validation
- **Processing**: Configurable AI provider transcription
- **Output**: Validated transcription with confidence scores
- **Storage**: Secure storage in `/data/transcriptions/{customer_id}/{call_sid}.json`

### 3. Analysis Phase
- **Agent**: SatisfactionAgent with input validation
- **Security**: Injection pattern detection, content sanitization
- **Processing**: LLM analysis with structured prompts
- **Output**: Satisfaction score (1-10), sentiment, insights
- **Storage**: Secure storage in `/data/analysis/{customer_id}/{call_sid}.json`

### 4. Results
- **Success**: Complete workflow results with metrics
- **Failure**: Detailed error reporting with security context
- **Monitoring**: Full metrics and security event logging

## Security Validation

### Input Validation Checks
```python
# Customer ID validation
customer_id.replace('-', '').replace('_', '').isalnum()

# File path validation
path.startswith('/var/projects/radicle/voiceagent/data/')

# Content sanitization
re.sub(r'[<>&"\']', '', text)  # Remove injection characters
re.sub(r'\x00-\x1f\x7f-\x9f', '', text)  # Remove control chars
```

### Threat Detection
- **Script Injection**: `<script>`, `javascript:`
- **Command Injection**: `eval(`, `exec(`, `system(`
- **SQL Injection**: `union select`, `drop table`
- **Path Traversal**: `../`, `..\\`, URL-encoded variants
- **Python Imports**: `import os`, `import sys`

## Deployment

### Dependencies
```bash
pip install -r requirements.txt
```

Key dependencies:
- `crewai==0.28.8` - Multi-agent framework
- `openai==1.12.0` - OpenAI API integration
- `anthropic==0.19.1` - Anthropic API integration
- `slowapi==0.1.8` - Rate limiting
- `prometheus-client==0.20.0` - Metrics collection
- `tenacity==8.2.3` - Retry logic

### Docker Deployment
```dockerfile
FROM python:3.11-slim

# Security: Create non-root user
RUN useradd --create-home --shell /bin/bash voiceagent
USER voiceagent

# Install dependencies
COPY requirements.txt /app/
RUN pip install --no-cache-dir -r requirements.txt

# Copy application
COPY --chown=voiceagent:voiceagent . /app/
WORKDIR /app

# Expose ports
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
  CMD curl -f http://localhost:8000/health || exit 1

# Start application
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### Production Checklist

#### Security
- [ ] All API keys configured via environment variables
- [ ] File access restricted to designated directories
- [ ] Rate limiting enabled for all providers
- [ ] Security monitoring active
- [ ] IP blocking configured
- [ ] HTTPS configured (reverse proxy)

#### Monitoring
- [ ] Prometheus metrics endpoint accessible
- [ ] Log aggregation configured
- [ ] Alert rules configured for:
  - High error rates (>10%)
  - Security violations
  - Rate limit exceeded
  - System resource exhaustion
- [ ] Dashboard configured for key metrics

#### Performance
- [ ] Provider rate limits optimized for usage
- [ ] Timeout values appropriate for workload
- [ ] Concurrent workflow limits set
- [ ] Resource limits configured (memory, CPU)
- [ ] Auto-scaling configured

#### Resilience
- [ ] Database backups automated
- [ ] Provider failover configured
- [ ] Error handling tested
- [ ] Load testing completed
- [ ] Disaster recovery plan documented

## Troubleshooting

### Common Issues

1. **High Rate Limit Violations**
   - Check provider rate limits: `GET /monitoring/security/summary`
   - Adjust `TRANSCRIPTION_RATE_LIMIT` and `ANALYSIS_RATE_LIMIT`
   - Monitor provider usage patterns

2. **Security Violations**
   - Review threats: `GET /monitoring/security/threats`
   - Check for false positives in content patterns
   - Adjust security thresholds if needed

3. **Workflow Failures**
   - Check metrics: `GET /api/v1/crewai/metrics`
   - Review logs for specific error patterns
   - Validate provider API keys and quotas

4. **Performance Issues**
   - Monitor system resources: `GET /monitoring/system/status`
   - Check concurrent workflow limits
   - Optimize provider timeout values

### Debug Mode

Enable detailed logging:
```bash
LOG_API_CALLS=true
```

**⚠️ Security Warning**: Only enable API call logging in development. Disable in production to prevent API key exposure.

## Contributing

When adding new features:
1. Follow existing security patterns
2. Add comprehensive input validation
3. Include rate limiting for external APIs
4. Add monitoring and metrics
5. Update security threat detection if needed
6. Add tests for security edge cases

## License

This implementation includes production-ready security features and should be reviewed by security teams before deployment.