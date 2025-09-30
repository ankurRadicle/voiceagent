# Phase 4: Production Deployment & Testing Guide

## 🎯 Overview

Phase 4 focuses on making the Voice Agent system production-ready with proper webhook configuration, security, monitoring, and deployment strategies.

---

## 🌐 Webhook Setup with ngrok (Local Testing)

### Step 1: Install ngrok
```bash
# Option 1: Download from website
# Visit: https://ngrok.com/download

# Option 2: Install via package manager (Ubuntu/Debian)
curl -s https://ngrok-agent.s3.amazonaws.com/ngrok.asc | sudo tee /etc/apt/trusted.gpg.d/ngrok.asc
echo "deb https://ngrok-agent.s3.amazonaws.com buster main" | sudo tee /etc/apt/sources.list.d/ngrok.list
sudo apt update && sudo apt install ngrok

# Option 3: Install via Homebrew (macOS)
brew install ngrok/ngrok/ngrok
```

### Step 2: Authenticate ngrok
```bash
# Sign up at https://ngrok.com and get your auth token
ngrok config add-authtoken YOUR_AUTH_TOKEN
```

### Step 3: Start Voice Agent Server
```bash
# Terminal 1: Start the Voice Agent
source venv/bin/activate
PYTHONPATH=/var/projects/radicle/voiceagent python app/main.py
```

### Step 4: Setup ngrok Tunnel
```bash
# Terminal 2: Run our setup script
./setup_ngrok.sh

# Or manually:
ngrok http 8000
```

### Step 5: Configure Environment
1. **Copy the HTTPS URL** from ngrok output (e.g., `https://abc123.ngrok.io`)
2. **Update your `.env` file:**
   ```bash
   WEBHOOK_BASE_URL=https://abc123.ngrok.io
   ```
3. **Restart the Voice Agent server** (Ctrl+C and restart)

---

## 📞 Twilio Configuration

### Step 1: Configure Phone Number Webhooks

In your Twilio Console:
1. Go to **Phone Numbers > Manage > Active numbers**
2. Click on your Twilio phone number
3. Set the webhook URLs:

**Voice Configuration:**
- **Webhook URL:** `https://your-ngrok-url.ngrok.io/webhook/voice/{customer_id}`
- **HTTP Method:** `POST`
- **Note:** You'll replace `{customer_id}` dynamically when making calls

**Status Callbacks:**
- **Status Callback URL:** `https://your-ngrok-url.ngrok.io/webhook/call-status`
- **Status Callback Method:** `POST`
- **Status Callback Events:** Select all events

### Step 2: Test Webhook Connectivity
```bash
# Test the webhook endpoint
curl https://your-ngrok-url.ngrok.io/webhook/test

# Expected response:
# {"message": "Webhook is working", "timestamp": "...", "service": "voice-agent"}
```

---

## 🧪 End-to-End Testing Workflow

### Test 1: System Health Check
```bash
# Check all components
curl http://localhost:8000/api/v1/dashboard

# Verify ngrok tunnel
curl https://your-ngrok-url.ngrok.io/health
```

### Test 2: Customer Management
```bash
# Add a test customer with your phone number
curl -X POST http://localhost:8000/api/v1/customers \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Test User",
    "phone_number": "YOUR_PHONE_NUMBER",
    "questions": [
      "How are you feeling today?",
      "What is your favorite color?"
    ],
    "priority": 1
  }'
```

### Test 3: Initiate Test Call
```bash
# Get the customer ID from the previous response, then:
curl -X POST http://localhost:8000/api/v1/call/customer/cust_XXXXXXXX
```

### Test 4: Monitor Call Progress
```bash
# Monitor call status
curl http://localhost:8000/api/v1/call/status

# Check call records
curl http://localhost:8000/api/v1/call-records

# View recordings (after call completes)
curl http://localhost:8000/api/v1/recordings
```

### Test 5: Post-Call Analysis
```bash
# Get customer's recordings
curl http://localhost:8000/api/v1/recordings?customer_id=cust_XXXXXXXX

# Analyze recording quality
curl -X POST http://localhost:8000/api/v1/recordings/{filename}/analyze

# Transcribe the recording
curl -X POST "http://localhost:8000/api/v1/recordings/{filename}/transcribe?engine=google"

# Get transcription summary
curl http://localhost:8000/api/v1/customers/cust_XXXXXXXX/transcription-summary
```

---

## 🔒 Security Configuration

### Environment Variables Security
```bash
# Never commit .env files to version control
echo ".env" >> .gitignore

# Use environment-specific configs
cp .env.example .env.local
cp .env.example .env.production
```

### API Rate Limiting
```python
# Add to requirements.txt
slowapi==0.1.9

# Will implement rate limiting in security updates
```

### Webhook Security
```python
# Twilio webhook signature verification is already implemented
# Ensure your auth tokens are secure
```

---

## 📊 Monitoring & Logging

### Application Logs
```bash
# View real-time logs
tail -f app.log

# Search for errors
grep "ERROR" app.log

# Monitor call activity
grep "Call initiated\|Call completed" app.log
```

### Health Monitoring
```bash
# Set up periodic health checks
*/5 * * * * curl -f http://localhost:8000/health || echo "Voice Agent is down!"
```

### Performance Metrics
```bash
# Monitor API performance
curl http://localhost:8000/api/v1/analytics/recordings

# Check storage usage
curl http://localhost:8000/api/v1/storage/stats
```

---

## 🚀 Production Deployment Options

### Option 1: Cloud VM Deployment
```bash
# Deploy on AWS EC2, Google Cloud, or Azure VM
# 1. Setup VM with Python 3.12+
# 2. Clone repository
# 3. Install dependencies
# 4. Configure reverse proxy (Nginx)
# 5. Use process manager (PM2, systemd)
# 6. Configure SSL certificate
```

### Option 2: Docker Deployment
```dockerfile
# Dockerfile (to be created in next steps)
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### Option 3: Serverless Deployment
```bash
# AWS Lambda with Mangum
# Google Cloud Functions
# Vercel/Netlify Functions
```

---

## ⚡ Performance Optimization

### Database Migration (Future)
```python
# For production, consider migrating from JSON to:
# - PostgreSQL for relational data
# - MongoDB for document storage
# - Redis for caching
```

### Caching Strategy
```python
# Implement caching for:
# - Customer data lookups
# - Call status queries
# - Audio analytics results
```

### Concurrent Processing
```python
# Already implemented:
# - Async operations throughout
# - Concurrent file processing
# - Batch operations
```

---

## 🧪 Testing Checklist

### Before Production:
- [ ] ngrok tunnel working
- [ ] Twilio webhooks configured
- [ ] Test call completes successfully
- [ ] Audio recording works
- [ ] Quality analysis functions
- [ ] Transcription works
- [ ] Call status tracking accurate
- [ ] Customer management working
- [ ] Analytics endpoints functional
- [ ] Error handling tested
- [ ] Security measures in place

### Production Readiness:
- [ ] Environment variables secured
- [ ] Logging configured
- [ ] Monitoring setup
- [ ] Backup procedures
- [ ] SSL certificate installed
- [ ] Rate limiting enabled
- [ ] Error alerting configured
- [ ] Documentation complete

---

## 🆘 Troubleshooting

### Common Issues:

**ngrok tunnel not working:**
```bash
# Check if port 8000 is in use
lsof -i :8000
# Kill conflicting processes
kill -9 PID
```

**Twilio webhooks failing:**
```bash
# Check ngrok logs
ngrok http 8000 --log=stdout

# Verify webhook URLs in Twilio console
# Test webhook endpoints manually
```

**Audio quality issues:**
```bash
# Check audio files
curl http://localhost:8000/api/v1/recordings/{filename}/analyze

# Enhance poor quality recordings
curl -X POST http://localhost:8000/api/v1/recordings/{filename}/enhance
```

**Transcription failures:**
```bash
# Check Google Speech API quota
# Verify audio format compatibility
# Test with different engines
```

---

## 📈 Success Metrics

### Key Performance Indicators:
- **Call Success Rate:** >85%
- **Audio Quality Score:** >75 average
- **Transcription Accuracy:** >90%
- **System Uptime:** >99.5%
- **Response Time:** <2s for API calls
- **Webhook Response:** <5s processing time

### Business Metrics:
- Customer completion rate
- Average call duration
- Questions answered per call
- System reliability score
- Cost per successful call

---

This guide provides everything needed to deploy and test the Voice Agent system in a production environment with proper webhook configuration using ngrok for local testing.