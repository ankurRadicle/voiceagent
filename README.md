# Voice Agent System

An automated voice calling system built with FastAPI that calls customers, asks questions, records responses, and manages call status.

## Project Structure

```
voiceagent/
├── app/
│   ├── __init__.py
│   ├── main.py              # FastAPI application entry point
│   ├── models/
│   │   ├── __init__.py
│   │   ├── customer.py      # Customer data models
│   │   └── call_status.py   # Call status models
│   ├── services/            # Business logic services (Phase 2)
│   ├── api/                 # API endpoints (Phase 2)
│   └── config/
│       ├── __init__.py
│       └── settings.py      # Configuration management
├── data/
│   ├── customers.json       # Customer information
│   ├── call_status.json     # Call results and status
│   └── recordings/          # Audio files storage
├── requirements.txt
├── .env                     # Environment variables
└── README.md
```

## Phase 1 Setup (Completed)

### Installation

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Configure environment variables:
```bash
cp .env.example .env
# Edit .env with your Twilio credentials
```

3. Run the application:
```bash
python app/main.py
```

Or using uvicorn directly:
```bash
uvicorn app.main:app --host localhost --port 8000 --reload
```

## Configuration

Update the `.env` file with your Twilio credentials:

- `TWILIO_ACCOUNT_SID`: Your Twilio Account SID
- `TWILIO_AUTH_TOKEN`: Your Twilio Auth Token  
- `TWILIO_PHONE_NUMBER`: Your Twilio phone number
- `WEBHOOK_BASE_URL`: Your public URL for webhooks (use ngrok for development)

## API Endpoints

### Phase 1 Endpoints

- `GET /` - Health check
- `GET /health` - Detailed health check with system status

## Data Models

### Customer Model
- `id`: Unique customer identifier
- `name`: Customer name
- `phone_number`: Phone number (automatically formatted)
- `email`: Optional email address
- `questions`: List of questions to ask
- `priority`: Priority level (1-5, 1 being highest)
- `attempts`: Number of call attempts made
- `max_attempts`: Maximum allowed attempts

### Call Record Model
- `customer_id`: Reference to customer
- `call_status`: Current status (initiated, answered, completed, etc.)
- `call_duration`: Duration in seconds
- `responses_recorded`: Number of responses captured
- `audio_files`: List of recorded audio file paths
- `call_sid`: Twilio call identifier

## Sample Data

The system includes sample customer data in `data/customers.json` with 3 test customers and their questions.

## Next Steps

Phase 2 will include:
- Twilio integration service
- File management service  
- API endpoints for call management
- Webhook handlers for Twilio callbacks