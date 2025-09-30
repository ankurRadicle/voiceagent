# CrewAI Agent Workflow Plan for Voice Agent System

## Overview
Integration of CrewAI framework to automate post-call processing with two specialized agents for transcription and satisfaction analysis.

## Workflow Architecture

### Trigger Point
- **Event**: Call completion webhook (`POST /webhook/call-status`)
- **Data Available**: `call_sid`, `customer_id`, recording files in `data/recordings/`

## Agent Workflow

### Agent 1: Transcription Agent
**Role**: Audio-to-Text Converter
**Goal**: Convert call recordings to accurate text transcriptions
**Backstory**: Expert in speech recognition and audio processing

**Tasks**:
1. Retrieve recording file from `data/recordings/{customer_id}/`
2. Use configurable speech-to-text API (OpenAI Whisper, Novita.ai, Azure Speech, Google Speech)
3. Store transcription with metadata (timestamp, confidence scores)
4. Pass transcription data to Agent 2

**Tools**:
- File system access for recordings
- Multi-provider API integration (configurable)
- Audio processing utilities

### Agent 2: Satisfaction Analysis Agent
**Role**: Customer Satisfaction Evaluator
**Goal**: Analyze customer responses against survey questions and rate satisfaction
**Backstory**: Customer experience analyst specialized in sentiment evaluation

**Tasks**:
1. Receive transcription from Agent 1
2. Retrieve original questions from customer data
3. Match responses to specific questions
4. Analyze sentiment and satisfaction level (1-10 scale)
5. Generate satisfaction report with recommendations

**Tools**:
- Multi-provider LLM integration (OpenAI GPT, Novita.ai models, Anthropic Claude, etc.)
- Customer data access
- Sentiment analysis capabilities

## Integration Points

### Input Sources
- Customer questions from `data/customers.json`
- Call recordings from `data/recordings/`
- Call metadata from existing API endpoints

### Output Destinations
- Transcription storage: New endpoint `/api/v1/transcriptions/{call_sid}`
- Satisfaction scores: Update customer records with satisfaction data
- Reports: Generate analysis reports for dashboard

## Technical Implementation

### CrewAI Crew Configuration
```python
crew = Crew(
    agents=[transcription_agent, satisfaction_agent],
    tasks=[transcription_task, analysis_task],
    process=Process.sequential,
    verbose=True
)
```

### Webhook Integration
- Modify existing `/webhook/call-status` to trigger CrewAI workflow
- Pass call completion data to crew execution
- Handle async processing for non-blocking call completion

### Data Flow
1. Call completes → Webhook triggered
2. CrewAI crew activated with call metadata
3. Agent 1 processes audio → generates transcription
4. Agent 2 analyzes transcription → generates satisfaction score
5. Results stored in system database
6. Dashboard updated with new insights

## File Structure
```
app/
├── agents/
│   ├── __init__.py
│   ├── transcription_agent.py
│   ├── satisfaction_agent.py
│   └── crew_manager.py
├── tasks/
│   ├── __init__.py
│   ├── transcription_task.py
│   └── analysis_task.py
├── tools/
│   ├── __init__.py
│   ├── api_tools.py
│   └── file_tools.py
├── providers/
│   ├── __init__.py
│   ├── base_provider.py
│   ├── openai_provider.py
│   ├── novita_provider.py
│   ├── azure_provider.py
│   └── google_provider.py
└── config/
    ├── __init__.py
    └── provider_config.py
```

## Configuration & Provider System

### Provider Configuration
Environment variables for flexible API selection:
```bash
# Transcription Provider
TRANSCRIPTION_PROVIDER=novita  # openai|novita|azure|google
NOVITA_API_KEY=your_novita_key
OPENAI_API_KEY=your_openai_key
AZURE_SPEECH_KEY=your_azure_key
GOOGLE_CLOUD_KEY=your_google_key

# LLM Provider for Analysis
LLM_PROVIDER=novita  # openai|novita|anthropic|azure
NOVITA_LLM_MODEL=meta-llama/llama-3.1-8b-instruct
OPENAI_MODEL=gpt-4
```

### Provider Interface
```python
class BaseProvider:
    def transcribe(self, audio_file: str) -> TranscriptionResult
    def analyze_sentiment(self, text: str, questions: list) -> AnalysisResult
```

### Supported Providers

#### Transcription Providers
- **OpenAI Whisper**: Industry standard, high accuracy
- **Novita.ai**: Cost-effective alternative with multiple models
- **Azure Speech**: Enterprise-grade with custom models
- **Google Speech**: Real-time and batch processing

#### LLM Analysis Providers  
- **OpenAI GPT**: GPT-4, GPT-3.5-turbo
- **Novita.ai**: Llama 3.1, Mistral, other open models
- **Anthropic**: Claude models
- **Azure OpenAI**: Enterprise GPT models

## Dependencies
- `crewai`
- `requests` (for HTTP API calls)
- `pydantic`
- Provider-specific SDKs (optional, fallback to REST)
- Integration with existing FastAPI structure

## Success Metrics
- Transcription accuracy >95%
- Processing time <60 seconds per call
- Satisfaction score correlation with manual reviews >85%