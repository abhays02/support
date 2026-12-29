<!-- flight-log-visuals:start -->
<p align="center"><img src="docs/flight-log/flight-log-motion.gif" width="720" alt="Support Ticket Triage Agent — Flight-Log project identity" /></p>
<p align="center"><img src="docs/flight-log/flight-log-workflow.gif" width="720" alt="Documented workflow: Submit ticket → Classify issue → Suggest next" /></p>
<!-- flight-log-visuals:end -->

# Support Ticket Triage Agent

A simple support ticket classification system that uses an LLM to categorize tickets and match them against a knowledge base.

## What It Does

- Takes a support ticket description
- Classifies it (category, severity)
- Searches knowledge base for similar issues
- Returns whether it's a `known_issue` or `new_issue`
- Suggests next steps

## Requirements

- Docker and Docker Compose
- OpenRouter API key (get one at https://openrouter.ai)

## Running Locally

1. Clone the repo and create `.env` file in the `backend/` folder:

```
OPENROUTER_API_KEY=your_key_here
```

2. Create required directories for Docker volumes:

```bash
mkdir data uploads
```

3. Start with Docker:

```bash
docker-compose up --build
```

4. Open http://localhost:8000 in your browser

## API

### POST /triage

Main endpoint for ticket classification.

**Request:**
```json
{
  "description": "Checkout keeps failing with error 500 on mobile"
}
```

**Response:**
```json
{
  "ticket_id": "TKT-20251201-A1B2",
  "summary": "Checkout failure with 500 error on mobile devices",
  "category": "Bug",
  "severity": "High",
  "related_issues": [
    {
      "id": "KB-001",
      "title": "Checkout fails on mobile with 500 error",
      "score": 0.82,
      "suggested_steps": "1) Clear app cache\n2) Update to latest version\n3) Try on WiFi instead of mobile data",
      "resolution_time": "within 24 hours"
    }
  ],
  "issue_type": "known_issue",
  "next_step": "Attach KB article and respond to user with suggested steps",
  "suggested_steps": "1) Clear app cache..."
}
```

### Testing with curl

Health check:
```bash
curl http://localhost:8000/health
```

Triage a ticket:
```bash
curl -X POST http://localhost:8000/triage -H "Content-Type: application/json" -d "{\"description\": \"I cannot login after resetting my password\"}"
```

Chat conversation (optional UI flow):
```bash
# Start conversation
curl -X POST http://localhost:8000/conversation/start

# Send message (use conversation_id from above)
curl -X POST http://localhost:8000/conversation/chat -H "Content-Type: application/json" -d "{\"conversation_id\": \"abc123\", \"message\": \"My payment failed but money was deducted\"}"
```

## Running Tests

```bash
docker-compose exec triage-agent python -m pytest tests/ -v
```

Or locally:
```bash
cd backend
pip install -r requirements.txt
pytest -v
```

## Project Structure

```
backend/
  app/
    main.py          # FastAPI endpoints
    models.py        # Request/response models
    kb_search.py     # TF-IDF knowledge base search
    llm_service.py   # LLM API calls
    conversation.py  # Chat flow logic
  tests/
    test_triage.py   # Unit tests
  knowledge_base.json
frontend/
  src/
    App.tsx          # Main UI
Dockerfile
docker-compose.yml
```

## How It Works

### Agent Design

1. User submits ticket description
2. LLM extracts summary, category, severity (single API call)
3. KB search runs TF-IDF similarity against known issues
4. If match score >= 55%, it's a `known_issue`, otherwise `new_issue`
5. Response includes suggested next steps based on issue type
6. Submited Ticket is visible /data directory csv file

### Tools

- `search_kb(query)` - TF-IDF search against knowledge base
- `classify_ticket(description)` - LLM classification call
- `adjust_severity(result)` - Rule-based override for critical keywords

### Trade-offs

- TF-IDF instead of embeddings: simpler, no external dependency, good enough for small KB
- Single LLM call: faster response, lower cost
- In-memory KB: fine for 15 entries, would need a vector DB at scale

## Production Considerations

### Deployment
- Run as container on AWS ECS or Kubernetes
- Horizontal scaling based on request count
- Health check endpoint at `/health`

### Logging and Monitoring
- Structured JSON logs for easy parsing
- Track: request latency, LLM token usage, KB hit rate
- Alert on error spikes or LLM API failures

### Configuration
- API keys via environment variables (never in code)
- Use secrets manager (AWS Secrets Manager, Vault) in production
- Different configs per environment (dev/staging/prod)

### Performance
- Cache repeated KB searches with Redis
- Rate limit: 100 requests/min per client
- 30s timeout on LLM calls with fallback to keyword classification
- Used smaller models for classification to reduce cost

## Knowledge Base Format

The KB file (`knowledge_base.json`) contains entries like:

```json
{
  "id": "KB-001",
  "title": "Checkout fails on mobile with 500 error",
  "category": "Bug",
  "symptoms": ["500 error", "mobile", "checkout", "payment failed"],
  "tags": ["mobile", "checkout", "critical"],
  "suggested_steps": "1) Clear app cache\n2) Update app\n3) Try WiFi",
  "resolution_time": "within 24 hours"
}
```

15 entries covering common e-commerce issues: login, payments, orders, etc.
