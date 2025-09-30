# Voice Agent System - Complete Workflow Guide

## 🎯 System Overview

The Voice Agent System provides enterprise-grade automated customer calling with advanced audio processing:
**Customer Data → Outbound Calls → Questions → Enhanced Audio Recording → Transcription → Analytics**

### ✨ Phase 3 Enhancement Features
- **Real-time Audio Quality Analysis** - Automatic scoring and validation
- **Audio Enhancement** - Noise reduction and quality optimization  
- **Multi-Engine Transcription** - Google Speech, Whisper, Azure support
- **Sentiment Analysis** - Automatic transcript analysis
- **Advanced Analytics** - Quality trends and customer insights
- **Batch Processing** - Bulk operations for recordings

---

## 🚀 System Setup

### 1. Start the Server
```bash
source venv/bin/activate
PYTHONPATH=/var/projects/radicle/voiceagent python app/main.py
```
- **Server URL:** `http://localhost:8000`
- **API Docs:** `http://localhost:8000/docs`
- **Health Check:** `http://localhost:8000/health`

### 2. Configure Twilio (`.env` file)
```bash
TWILIO_ACCOUNT_SID=your_actual_sid
TWILIO_AUTH_TOKEN=your_actual_token  
TWILIO_PHONE_NUMBER=+1234567890
WEBHOOK_BASE_URL=https://your-ngrok-url.com
```

### 3. Setup ngrok for Webhooks
```bash
ngrok http 8000
```
Copy the HTTPS URL to `WEBHOOK_BASE_URL` in `.env`

---

## 📋 Complete API Reference

### Customer Management

| Endpoint | Method | Purpose | Example |
|----------|--------|---------|---------|
| `/api/v1/customers` | GET | List all customers | Get customer queue |
| `/api/v1/customers?pending_only=true` | GET | List callable customers | See who's left to call |
| `/api/v1/customers/{id}` | GET | Get specific customer | View customer details |
| `/api/v1/customers` | POST | Add new customer | Add to calling queue |
| `/api/v1/customers/{id}` | DELETE | Remove customer | Clean up queue |

### Call Management

| Endpoint | Method | Purpose | Example |
|----------|--------|---------|---------|
| `/api/v1/call/customer/{id}` | POST | Call single customer | Manual call trigger |
| `/api/v1/call/bulk?max_calls=5` | POST | Call multiple customers | Batch processing |
| `/api/v1/call/status` | GET | System call statistics | Monitor performance |

### Call Records

| Endpoint | Method | Purpose | Example |
|----------|--------|---------|---------|
| `/api/v1/call-records` | GET | All call history | Review past calls |
| `/api/v1/call-records?customer_id=cust_001` | GET | Customer's call history | Specific customer |
| `/api/v1/call-records?limit=10` | GET | Recent calls only | Latest activity |
| `/api/v1/call-records/{call_sid}` | GET | Specific call details | Deep dive |

### Recording Management

| Endpoint | Method | Purpose | Example |
|----------|--------|---------|---------|
| `/api/v1/recordings` | GET | List all audio files | Browse recordings |
| `/api/v1/recordings?customer_id=cust_001` | GET | Customer's recordings | Filter by customer |
| `/api/v1/recordings/{filename}` | GET | Recording file info | File details |
| `/api/v1/recordings/{filename}` | DELETE | Delete recording | Clean up storage |
| `/api/v1/recordings/cleanup?days_old=30` | POST | Bulk cleanup | Remove old files |
| `/api/v1/recordings/{filename}/stream` | GET | Stream audio file | Real-time playback |
| `/api/v1/recordings/{filename}/download` | GET | Download recording | File access |
| `/api/v1/recordings/{filename}/analyze` | POST | Analyze audio quality | Quality metrics |
| `/api/v1/recordings/{filename}/enhance` | POST | Enhance audio | Noise reduction |
| `/api/v1/recordings/{filename}/convert` | POST | Convert format | Format optimization |
| `/api/v1/recordings/{filename}/transcribe` | POST | Transcribe to text | Speech-to-text |

### System Management

| Endpoint | Method | Purpose | Example |
|----------|--------|---------|---------|
| `/api/v1/dashboard` | GET | System overview | Complete status |
| `/api/v1/system/backup` | POST | Create data backup | Data protection |
| `/api/v1/storage/stats` | GET | Storage statistics | Disk usage |

### Advanced Audio & Analytics

| Endpoint | Method | Purpose | Example |
|----------|--------|---------|---------|
| `/api/v1/transcriptions/analyze?transcript=text` | POST | Analyze transcript | Sentiment analysis |
| `/api/v1/customers/{id}/transcription-summary` | GET | Customer transcripts | Complete summary |
| `/api/v1/transcriptions/bulk` | POST | Bulk transcription | Process multiple |
| `/api/v1/recordings/batch-process` | POST | Batch operations | Bulk enhancement |
| `/api/v1/analytics/recordings` | GET | Recording analytics | Quality statistics |
| `/api/v1/analytics/quality-trends` | GET | Quality trends | Performance over time |

---

## 🔄 Step-by-Step Call Workflow

### Phase 1: Pre-Call Setup
1. **Check System Status**
   ```bash
   curl http://localhost:8000/api/v1/dashboard
   ```

2. **View Pending Customers**
   ```bash
   curl http://localhost:8000/api/v1/customers?pending_only=true
   ```

3. **Add New Customer (Optional)**
   ```bash
   curl -X POST http://localhost:8000/api/v1/customers \
   -H "Content-Type: application/json" \
   -d '{
     "name": "Jane Doe",
     "phone_number": "5551234567",
     "questions": [
       "How satisfied are you with our service?",
       "Would you recommend us?"
     ],
     "priority": 1
   }'
   ```

### Phase 2: Call Initiation

#### Option A: Single Customer Call
```bash
curl -X POST http://localhost:8000/api/v1/call/customer/cust_001
```
**Response:**
```json
{
  "message": "Call initiated successfully",
  "customer_id": "cust_001",
  "call_sid": "CA1234567890abcdef"
}
```

#### Option B: Bulk Calling
```bash
curl -X POST "http://localhost:8000/api/v1/call/bulk?max_calls=5"
```
**Response:**
```json
{
  "success": true,
  "calls_initiated": 5,
  "failed_calls": 0,
  "call_sids": ["CA123...", "CA456..."]
}
```

### Phase 3: Automatic Call Flow (Webhooks)

Once a call is initiated, this happens automatically:

1. **Customer Answers → Greeting**
   - Webhook: `POST /webhook/voice/{customer_id}`
   - TwiML plays: *"Hello [Name], this is an automated survey..."*

2. **Question Sequence Begins**
   - Webhook: `POST /webhook/start-questions/{customer_id}`
   - First question asked via text-to-speech

3. **Response Recording**
   - Webhook: `POST /webhook/process-response/{customer_id}/{question_index}`
   - Customer response recorded and saved
   - Next question asked OR call completed

4. **Call Completion**
   - Webhook: `POST /webhook/call-status`
   - Thank you message played
   - Call status updated to "completed"
   - Customer removed from pending queue

### Phase 4: Enhanced Post-Call Analysis

1. **Check Call Results**
   ```bash
   curl http://localhost:8000/api/v1/call-records?customer_id=cust_001
   ```

2. **View & Analyze Recordings**
   ```bash
   # List recordings
   curl http://localhost:8000/api/v1/recordings?customer_id=cust_001
   
   # Analyze recording quality
   curl -X POST http://localhost:8000/api/v1/recordings/{filename}/analyze
   
   # Stream audio for playback
   curl http://localhost:8000/api/v1/recordings/{filename}/stream
   ```

3. **Transcription & Sentiment Analysis**
   ```bash
   # Transcribe individual recording
   curl -X POST "http://localhost:8000/api/v1/recordings/{filename}/transcribe?engine=google"
   
   # Get customer transcription summary
   curl http://localhost:8000/api/v1/customers/cust_001/transcription-summary
   
   # Bulk transcribe all recordings
   curl -X POST http://localhost:8000/api/v1/transcriptions/bulk
   ```

4. **Advanced Analytics**
   ```bash
   # Recording analytics
   curl http://localhost:8000/api/v1/analytics/recordings
   
   # Quality trends over time
   curl http://localhost:8000/api/v1/analytics/quality-trends
   
   # System statistics
   curl http://localhost:8000/api/v1/call/status
   ```

5. **Audio Enhancement (if needed)**
   ```bash
   # Enhance poor quality recordings
   curl -X POST http://localhost:8000/api/v1/recordings/{filename}/enhance
   
   # Convert to different format
   curl -X POST "http://localhost:8000/api/v1/recordings/{filename}/convert?output_format=wav&sample_rate=16000"
   
   # Batch process multiple recordings
   curl -X POST "http://localhost:8000/api/v1/recordings/batch-process?operations=analyze,enhance,transcribe"
   ```

---

## 📊 Data Flow Architecture

```
📁 data/customers.json
    ↓ (API reads)
🖥️  FastAPI Server + Advanced Audio Pipeline
    ↓ (initiates call)
☎️  Twilio Voice API
    ↓ (webhooks handle flow)
🎤 Customer Responses
    ↓ (enhanced processing)
🔊 Audio Enhancement & Quality Analysis
    ↓ (recordings saved & analyzed)
📁 data/recordings/ (with quality scores)
    ↓ (transcription)
📝 Speech-to-Text + Sentiment Analysis
    ↓ (status & analytics updated)
📁 data/call_status.json + Analytics
```

---

## 🎯 Complete Example Workflow

```bash
# 1. Start system
python app/main.py

# 2. Check pending customers
curl http://localhost:8000/api/v1/customers?pending_only=true

# 3. Call first customer
curl -X POST http://localhost:8000/api/v1/call/customer/cust_001

# 4. Monitor progress (system handles call automatically)
curl http://localhost:8000/api/v1/call-records

# 5. Check recordings after call
curl http://localhost:8000/api/v1/recordings?customer_id=cust_001

# 6. View system stats
curl http://localhost:8000/api/v1/dashboard
```

---

## 🛡️ Error Handling

| Error | Status | Cause | Solution |
|-------|--------|-------|---------|
| Customer not found | 404 | Invalid customer_id | Check customer exists |
| Max attempts exceeded | 400 | Customer called too many times | Reset attempts or remove |
| Twilio API error | 500 | Invalid credentials/phone | Check Twilio config |
| Webhook timeout | 500 | Network issues | Check ngrok/connectivity |

---

## 📱 Customer Experience

1. **Phone rings** → Customer answers
2. **Greeting plays** → *"Hello John, this is an automated survey..."*
3. **Questions asked** → *"Question 1 of 3: How satisfied are you..."*
4. **Customer speaks** → Response recorded after beep
5. **Next question** → Process repeats for each question
6. **Thank you** → *"Thank you John for completing our survey"*
7. **Call ends** → Customer hangs up or system disconnects

---

## 🔧 System Monitoring

### Real-time Monitoring
- **Active Calls:** Check `/api/v1/call-records` for in-progress calls
- **System Health:** Use `/api/v1/dashboard` for overview
- **Storage Usage:** Monitor `/api/v1/storage/stats`

### Maintenance Tasks
- **Daily:** Check call success rates
- **Weekly:** Clean up old recordings
- **Monthly:** Backup customer and call data

---

## 🎉 Success Metrics

- **Call Success Rate:** >85% completion
- **Response Quality:** >90% questions answered
- **System Uptime:** >99% availability
- **Storage Management:** Automatic cleanup working

This workflow enables complete hands-off operation: load customers → trigger calls → system handles everything → review results!