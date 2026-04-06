# AI Content API

A FastAPI-based REST API for AI-powered content generation, portfolio scraping, and sentiment analysis.

## Project Structure

```
ai-content-api/
├── app/
│   ├── main.py          # FastAPI application entry point
│   ├── api/             # API route handlers
│   ├── services/        # Business logic services
│   ├── models/          # Database models
│   ├── schemas/         # Pydantic request/response schemas
│   ├── core/            # Core configuration, security, dependencies
│   └── templates/       # Jinja2 HTML templates
├── alembic/             # Database migrations
│   ├── versions/        # Migration scripts
│   └── env.py           # Alembic configuration
├── tests/               # Test suite
├── requirements.txt     # Python dependencies
├── Dockerfile           # Production Docker image
├── docker-compose.yml   # Docker Compose for full stack
├── .env.example         # Environment variables template
└── README.md           # This file
```

## Quick Start

### Local Development

1. **Create a virtual environment:**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure environment variables:**
   ```bash
   cp .env.example .env
   # Edit .env with your configuration
   ```

4. **Run database migrations:**
   ```bash
   alembic upgrade head
   ```

5. **Run the development server:**
   ```bash
   uvicorn app.main:app --reload
   ```

6. **Visit the API documentation:**
   - Swagger UI: http://localhost:8000/docs
   - ReDoc: http://localhost:8000/redoc

### Running Tests

```bash
pytest tests/ -v
```

## Production Deployment

> **Note:** This project uses **SQLite** by default. For production, you can continue with SQLite or optionally switch to PostgreSQL if you need multi-user concurrent access.

### Option 1: Docker Compose (Recommended)

1. **Copy and configure environment:**
   ```bash
   cp .env.example .env
   # Edit .env with your production values
   ```

2. **Generate a secure secret key:**
   ```bash
   python -c 'import secrets; print(secrets.token_urlsafe(32))'
   ```

3. **Start the stack:**
   ```bash
   docker-compose up -d --build
   ```

4. **Check the logs:**
   ```bash
   docker-compose logs -f api
   ```

5. **Verify deployment:**
   - Open browser: http://localhost:8000
   - Health check: http://localhost:8000/health

### Option 2: Manual Deployment (SQLite)

1. **Set up the server (Ubuntu/Debian):**
   ```bash
   sudo apt update
   sudo apt install -y python3.11 python3.11-venv nginx
   ```

2. **Clone and set up the application:**
   ```bash
   cd /opt
   git clone <your-repo> ai-content-api
   cd ai-content-api
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```

3. **Configure environment:**
   ```bash
   cp .env.example .env
   # Edit .env with production values
   ```

4. **Run migrations:**
   ```bash
   alembic upgrade head
   ```

5. **Start with Gunicorn:**
   ```bash
   gunicorn app.main:app \
       --workers 4 \
       --worker-class uvicorn.workers.UvicornWorker \
       --bind 0.0.0.0:8000 \
       --timeout 120 \
       --access-logfile - \
       --error-logfile -
   ```

### Option 3: Cloud Deployment

#### Railway / Render
- Connect your GitHub repository
- Set environment variables in the dashboard
- Deploy automatically on push

#### Heroku
```bash
heroku create your-app-name
heroku config:set SECRET_KEY=$(python -c 'import secrets; print(secrets.token_urlsafe(32))')
heroku config:set OPENROUTER_API_KEY=your-key
git push heroku main
heroku run alembic upgrade head
```

> **Optional: PostgreSQL for Production** - If you need PostgreSQL instead of SQLite for production (for concurrent access), update `DATABASE_URL` in `.env`:
> ```
> DATABASE_URL=postgresql+psycopg2://user:password@localhost:5432/ai_content_db
> ```

## Environment Variables

| Variable | Description | Default | Required |
|----------|-------------|---------|----------|
| `ENVIRONMENT` | Environment (development/production) | production | Yes |
| `DEBUG` | Enable debug mode | False | Yes |
| `SECRET_KEY` | Secret key for sessions | - | **Yes (production)** |
| `DATABASE_URL` | Database connection string | sqlite:///./content_api.db | Yes |
| `OPENROUTER_API_KEY` | OpenRouter API key | - | **Yes** |
| `OPENROUTER_AI_MODEL` | AI model to use | qwen/qwen3.6-plus:free | No |
| `CORS_ORIGINS` | Allowed CORS origins | http://localhost:3000 | No |
| `RATE_LIMIT_PER_MINUTE` | API rate limit | 30 | No |
| `SENTRY_DSN` | Sentry error monitoring DSN | - | No |

See `.env.example` for all available options.

## API Endpoints

### Scraper
- `GET /scraper/` - Scraper UI
- `POST /scraper/api/scrape` - Scrape a portfolio website
- `GET /scraper/api/data` - Get saved portfolio data
- `GET /scraper/api/status` - Check scraping status
- `POST /scraper/api/load-demo` - Load demo data

### Analysis
- `GET /analysis/` - Analysis UI
- `POST /analysis/api/sentiment` - Run sentiment analysis
- `GET /analysis/api/history` - Get analysis history
- `GET /analysis/api/{id}` - Get analysis details
- `DELETE /analysis/api/{id}` - Delete analysis

### Health
- `GET /health` - Health check
- `GET /health/ready` - Readiness check

## Security Features

- **CORS Protection** - Configurable allowed origins
- **Trusted Host Middleware** - Prevents host header attacks
- **Rate Limiting** - Prevents API abuse
- **URL Validation** - SSRF prevention (blocks localhost, private IPs)
- **SSL Verification** - Enabled for all external requests
- **Input Validation** - Pydantic schemas for all inputs
- **Error Handling** - No internal details exposed in production

## Database Migrations

```bash
# Create a new migration
alembic revision --autogenerate -m "description"

# Apply all migrations
alembic upgrade head

# Rollback one migration
alembic downgrade -1
```

## Monitoring

### Health Checks
- `/health` - Returns service health status
- `/health/ready` - Kubernetes readiness probe

### Logging
- Structured JSON logging (configurable)
- Request/response timing
- Error tracking with Sentry (optional)

### Metrics
- Log all API requests with status codes
- Track processing time per request
- Database connectivity monitoring

## License
Hammad