# GPT Usage Limiter

Multi-tenant budget-based proxy server for OpenAI API with cost monitoring, usage tracking, and budget limiting per period. Create multiple limiters with different budgets for different clients or projects.

## Features

- 💰 **Budget-Based Limiting** - Set budget limits per minute/hour/day/week/month/year
- 🏢 **Multi-Tenant** - Create multiple limiters for different clients/projects
- 🔒 **Transparent Proxy** - Works with any OpenAI SDK, just change baseURL
- 📊 **Usage Tracking** - Track requests, tokens, and cost per user
- 📈 **Analytics Dashboard** - Beautiful dashboard with interactive charts
- 💸 **Cost Monitoring** - Automatic cost calculation for all OpenAI models
- 🎯 **Per-Limiter Stats** - Detailed statistics and budget usage per limiter
- 🔧 **Easy Management** - Create, edit, delete, and toggle limiters via UI
- 🗄️ **SQLite Storage** - Persistent storage with automatic database management
- 🌐 **Azure OpenAI Support** - Works with both OpenAI and Azure OpenAI

## Quick Start

### Installation

```bash
# Clone repository
git clone <repo-url>
cd gpt-usage-limiter

# Install dependencies
pip install -r requirements.txt
```

### Running the Server

```bash
# Run with Python
python main.py

# Or with uvicorn
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

Server will be running at:
- 📊 Dashboard: http://localhost:8000
- 🔌 API: http://localhost:8000/api
- 📈 Health Check: http://localhost:8000/health

## How It Works

### 1. Create a Limiter via Dashboard

Access http://localhost:8000 and create a new limiter:
- **Name**: e.g., "Customer A - $20/day"
- **Budget Limit**: e.g., $20.00
- **Period**: day (or minute, hour, week, month, year)
- **Base URL**: https://api.openai.com (or Azure OpenAI URL)

You'll get a unique proxy endpoint like:
```
http://localhost:8000/v1/abc123def456
```

### 2. Use the Proxy Endpoint in Your Code

Just change the `baseURL` to your limiter's proxy endpoint:

#### Python

```python
from openai import OpenAI

client = OpenAI(
    api_key="your-openai-api-key",
    base_url="http://localhost:8000/v1/abc123def456"  # Your limiter endpoint
)

response = client.chat.completions.create(
    model="gpt-4o",
    messages=[{"role": "user", "content": "Hello!"}]
)
```

#### JavaScript/TypeScript

```typescript
import OpenAI from 'openai';

const client = new OpenAI({
  apiKey: 'your-openai-api-key',
  baseURL: 'http://localhost:8000/v1/abc123def456'  // Your limiter endpoint
});

const response = await client.chat.completions.create({
  model: 'gpt-4o',
  messages: [{ role: 'user', content: 'Hello!' }]
});
```

### 3. Monitor Usage

- View real-time statistics in the dashboard
- Check budget usage percentage
- See requests, tokens, and cost breakdown
- Monitor per-user statistics

## Budget Limit Response

When budget limit is exceeded, the proxy returns:

```json
{
  "error": {
    "message": "Budget limit exceeded for period 'day'. Current spend: $20.50 / $20.00",
    "type": "budget_limit_exceeded",
    "code": "budget_exceeded",
    "current_spend": 20.50,
    "budget_limit": 20.00,
    "period_type": "day",
    "period_start": "2025-10-10T00:00:00",
    "period_end": "2025-10-11T00:00:00"
  }
}
```

## Dashboard Features

### Budget Limiters Tab
- **Create Limiters** - Add new limiters with custom budgets and periods
- **3-Column Grid** - View all limiters in responsive grid layout
- **Limiter Cards** - Each card shows:
  - Active/Inactive status with color indicator
  - Budget limit and period type
  - Base URL and proxy endpoint
  - Copy button for quick endpoint copying
  - Load statistics button
- **Actions Dropdown** - Edit, Toggle (activate/deactivate), Delete
- **Search & Filter** - Search by name, code, or base URL
- **Pagination** - Navigate through limiters (6 per page)
- **Real-time Stats** - View current spend, remaining budget, and usage percentage

### Statistics Tab
- **Quick Stats Cards**:
  - Total Requests
  - Total Tokens
  - Total Cost
  - Active Users
- **Interactive Charts**:
  - Top Users by Cost (Bar Chart)
  - Cost Distribution by Limiter (Doughnut Chart)
  - Requests vs Tokens Comparison (Grouped Bar Chart)
- **Detailed User Table**:
  - Sortable by Cost, Requests, Tokens, or User ID
  - Shows limiter name, all usage metrics
  - Average cost per request
  - Row numbering

## Management API

### Limiter Management

#### Create Limiter
```bash
POST /api/limiters
Content-Type: application/json

{
  "name": "Customer A - $20/day",
  "budget_limit": 20.00,
  "period_type": "day",
  "base_url": "https://api.openai.com"
}
```

Response:
```json
{
  "success": true,
  "limiter": {
    "id": "uuid-here",
    "name": "Customer A - $20/day",
    "budget_limit": 20.00,
    "period_type": "day",
    "base_url": "https://api.openai.com",
    "limiter_code": "abc123def456",
    "is_active": true,
    "created_at": "2025-10-10T14:30:00"
  }
}
```

#### Get All Limiters
```bash
GET /api/limiters
```

#### Get Limiter Stats
```bash
GET /api/limiters/{limiter_id}/stats
```

Response:
```json
{
  "limiter_id": "uuid-here",
  "current_spend": 5.25,
  "budget_limit": 20.00,
  "remaining_budget": 14.75,
  "usage_percentage": 26.25,
  "total_requests": 150,
  "period_start": "2025-10-10T00:00:00",
  "period_end": "2025-10-11T00:00:00"
}
```

#### Update Limiter
```bash
PUT /api/limiters/{limiter_id}
Content-Type: application/json

{
  "name": "Customer A - $30/day",
  "budget_limit": 30.00,
  "period_type": "day",
  "is_active": true
}
```

#### Delete Limiter
```bash
DELETE /api/limiters/{limiter_id}
```

### Statistics API

#### Get All User Stats
```bash
GET /api/stats
```

Response:
```json
{
  "stats": [
    {
      "user_id": "sk-proj-abc123...",
      "limiter_id": "uuid-here",
      "limiter_name": "Customer A - $20/day",
      "total_requests": 150,
      "total_tokens": 45000,
      "total_cost": 5.25
    }
  ]
}
```

## Period Types

Budget limits can be set for different periods:

| Period | Description | Resets |
|--------|-------------|--------|
| `minute` | Per minute | Every minute |
| `hour` | Per hour | Every hour |
| `day` | Per day | Every day at midnight |
| `week` | Per week | Every Monday at midnight |
| `month` | Per month | First day of month |
| `year` | Per year | January 1st |

## Cost Calculation

Automatic cost calculation for all OpenAI models:

| Model | Prompt (per 1K tokens) | Completion (per 1K tokens) |
|-------|----------------------|---------------------------|
| gpt-4o | $0.0025 | $0.01 |
| gpt-4o-mini | $0.00015 | $0.0006 |
| gpt-4-turbo | $0.01 | $0.03 |
| gpt-4 | $0.03 | $0.06 |
| gpt-3.5-turbo | $0.0005 | $0.0015 |

### Azure OpenAI Support

Works seamlessly with Azure OpenAI:

```python
# Create limiter with Azure base URL
{
  "name": "Azure Customer",
  "budget_limit": 50.00,
  "period_type": "month",
  "base_url": "https://your-resource.openai.azure.com/openai/deployments/gpt-4o/chat/completions?api-version=2024-08-01-preview"
}
```

Then use the proxy endpoint with your Azure API key:
```python
client = OpenAI(
    api_key="your-azure-api-key",
    base_url="http://localhost:8000/v1/your-limiter-code"
)
```

## Architecture

```
┌──────────────┐
│   Client     │
│  (OpenAI SDK)│
└──────┬───────┘
       │
       ▼
┌─────────────────────────────────────┐
│  Proxy Server (FastAPI)             │
│                                     │
│  ┌───────────────────────────────┐ │
│  │  /v1/{limiter_code}/*         │ │
│  │  - Validate limiter           │ │
│  │  - Check budget limit         │ │
│  │  - Forward to OpenAI API      │ │
│  │  - Track usage & cost         │ │
│  └───────────────────────────────┘ │
│                                     │
│  ┌───────────────────────────────┐ │
│  │  Management Dashboard         │ │
│  │  - Create/Edit limiters       │ │
│  │  - View statistics            │ │
│  │  - Interactive charts         │ │
│  └───────────────────────────────┘ │
└─────────────┬───────────────────────┘
              │
              ▼
      ┌──────────────┐
      │  SQLite DB   │
      │  - Limiters  │
      │  - Stats     │
      │  - Usage     │
      └──────────────┘
              │
              ▼
      ┌──────────────┐
      │  OpenAI API  │
      │  (or Azure)  │
      └──────────────┘
```

## Project Structure

```
gpt-usage-limiter/
├── main.py                 # FastAPI app & proxy logic
├── models.py               # Pydantic models & database
├── database.py             # Database management
├── requirements.txt        # Python dependencies
├── example_client.py       # Example usage
├── .gitignore             # Git ignore file
├── README.md              # Documentation
└── static/
    └── index.html         # Management dashboard UI
```

## Use Cases

### 1. Multi-Customer SaaS
Create separate limiters for each customer with different budget tiers:
- Basic: $10/month
- Pro: $50/month
- Enterprise: $500/month

### 2. Department Budgets
Separate limiters for different departments in your organization:
- Marketing: $100/week
- Engineering: $500/week
- Support: $200/week

### 3. Project-Based Budgets
Create limiters for different projects with independent budgets:
- Project Alpha: $1000/month
- Project Beta: $500/month
- POC Projects: $50/month

### 4. Rate Limiting for Free Tier
Create limiters with small budgets for free tier users:
- Free User: $1/day
- Prevent abuse while offering free tier

## Deployment

### Production Checklist

- [ ] Set secure host/port configuration
- [ ] Add authentication for dashboard access
- [ ] Use HTTPS with reverse proxy (nginx/traefik)
- [ ] Set up database backups
- [ ] Configure logging and monitoring
- [ ] Set up alerts for budget thresholds
- [ ] Review and adjust default cost calculations

### Docker Deployment

```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

```bash
docker build -t gpt-usage-limiter .
docker run -p 8000:8000 -v $(pwd)/data:/app/data gpt-usage-limiter
```

## Troubleshooting

### Budget not being tracked correctly
- Check that limiter is active (not deactivated)
- Verify period type is correct
- Check if period has rolled over (e.g., new day started)

### Limiter not found error
- Verify limiter code in URL is correct
- Check if limiter was deleted
- Ensure limiter is active

### Dashboard not loading stats
- Click "Load Statistics" button on each limiter card
- Check browser console for errors
- Verify API endpoints are accessible

### Cost calculation seems wrong
- Verify model name matches OpenAI's naming
- Check if custom pricing is configured
- Review cost calculation in database

## Development

```bash
# Install dependencies
pip install -r requirements.txt

# Run with auto-reload
uvicorn main:app --reload --port 8000

# Test API
curl http://localhost:8000/health
curl http://localhost:8000/api/limiters
```

## Contributing

Contributions are welcome! Please:
1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Write tests if applicable
5. Submit a pull request

## License

MIT License

## Support

If you encounter issues or have questions:
- Open a GitHub issue
- Check existing documentation
- Review server logs for errors

---

**Made for managing OpenAI API budgets across multiple clients and projects**
