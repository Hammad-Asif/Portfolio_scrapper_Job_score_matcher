import json
import os
import subprocess
import sys
import logging
import re
from urllib.parse import urlparse
from fastapi import APIRouter, Request, HTTPException, Depends
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, HttpUrl
from typing import Optional
from slowapi import Limiter
from slowapi.util import get_remote_address
from ..core.config import settings

logger = logging.getLogger(__name__)
limiter = Limiter(key_func=get_remote_address)

router = APIRouter()

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
os.makedirs(DATA_DIR, exist_ok=True)
PORTFOLIO_DATA_PATH = os.path.join(DATA_DIR, "portfolio.json")

templates = Jinja2Templates(directory=os.path.join(os.path.dirname(os.path.dirname(__file__)), "templates"))

# URL validation pattern
URL_PATTERN = re.compile(r'^https?://[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}')


def validate_url(url: str) -> str:
    """Validate and sanitize URL to prevent SSRF attacks."""
    if not url or len(url) > settings.MAX_SCRAPE_URL_LENGTH:
        raise ValueError("URL is too long")
    
    if not URL_PATTERN.match(url):
        raise ValueError("Invalid URL format")
    
    parsed = urlparse(url)
    
    # Block internal/private IP addresses (SSRF prevention)
    blocked_hosts = [
        'localhost', '127.0.0.1', '0.0.0.0', '::1',
        '169.254.169.254',  # AWS metadata
        'metadata.google.internal',  # GCP metadata
    ]
    
    if parsed.hostname in blocked_hosts:
        raise ValueError("Access to internal hosts is not allowed")
    
    # Check if hostname is a private IP
    if parsed.hostname:
        # Block private IP ranges
        private_patterns = ['10.', '192.168.', '172.16.', '172.17.', '172.18.', '172.19.',
                          '172.20.', '172.21.', '172.22.', '172.23.', '172.24.', '172.25.',
                          '172.26.', '172.27.', '172.28.', '172.29.', '172.30.', '172.31.']
        for pattern in private_patterns:
            if parsed.hostname.startswith(pattern):
                raise ValueError("Access to private IP addresses is not allowed")
    
    # Check allowed domains if configured
    if settings.ALLOWED_SCRAPING_DOMAINS:
        if parsed.hostname not in settings.ALLOWED_SCRAPING_DOMAINS:
            raise ValueError(f"Domain {parsed.hostname} is not in the allowed domains list")
    
    return url


class ScrapeRequest(BaseModel):
    url: str
    wait_time: int = 5
    max_scrolls: int = 20
    use_playwright: bool = False
    model: Optional[str] = None  # Optional: specify a different model for this scrape


@router.get("/scraper/", response_class=HTMLResponse)
async def scraper_page(request: Request):
    """Main scraper UI page."""
    return templates.TemplateResponse("scraper.html", {"request": request})


@router.get("/scraper/api/status", response_class=JSONResponse)
async def get_scraping_status():
    """Check if portfolio data exists."""
    if os.path.exists(PORTFOLIO_DATA_PATH):
        with open(PORTFOLIO_DATA_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        return {"has_data": True, "source_url": data.get("source_url", ""), "scraped_at": data.get("scraped_at", "")}
    return {"has_data": False}


@router.post("/scraper/api/scrape", response_class=JSONResponse)
@limiter.limit(f"{settings.RATE_LIMIT_SCRAPER_PER_HOUR}/hour")
async def scrape_portfolio(request: Request, req: ScrapeRequest):
    """Scrape a portfolio website and save data using subprocess worker."""
    try:
        # Validate URL
        validated_url = validate_url(req.url)
    except ValueError as e:
        logger.warning(f"Invalid URL provided: {req.url} - {str(e)}")
        return JSONResponse(status_code=400, content={"status": "error", "message": str(e)})
    
    try:
        logger.info(f"Starting scrape of {validated_url} (playwright={req.use_playwright})")
        
        if req.use_playwright:
            worker_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "services", "scraper_worker_playwright.py")
        else:
            worker_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "services", "scraper_worker.py")
        
        # Build environment with model override if provided
        env_vars = {**os.environ, "PYTHONIOENCODING": "utf-8"}
        if req.model:
            env_vars["OPENROUTER_AI_MODEL"] = req.model
        
        result = subprocess.run(
            [sys.executable, worker_path, validated_url, str(req.max_scrolls)],
            capture_output=True,
            text=True,
            timeout=settings.SCRAPE_TIMEOUT_SECONDS,
            env=env_vars
        )
        
        if result.returncode != 0:
            raise Exception(f"Worker failed with exit code {result.returncode}")
        
        data = json.loads(result.stdout)

        logger.info(f"Scrape complete, saving to {PORTFOLIO_DATA_PATH}")
        with open(PORTFOLIO_DATA_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

        return {
            "status": "success",
            "message": "Portfolio scraped successfully",
            "data": data
        }
    except subprocess.TimeoutExpired:
        logger.warning(f"Scraping timed out for {validated_url}")
        return JSONResponse(status_code=504, content={"status": "error", "message": "Scraping timed out. The website may be slow to respond."})
    except subprocess.CalledProcessError as e:
        logger.error(f"Scraping process error for {validated_url}: {e.stderr}")
        return JSONResponse(
            status_code=500,
            content={"status": "error", "message": "Scraping failed due to a worker error"}
        )
    except json.JSONDecodeError:
        logger.error(f"Invalid JSON output from scraper for {validated_url}")
        return JSONResponse(
            status_code=500,
            content={"status": "error", "message": "Scraping failed: invalid response from worker"}
        )
    except Exception as e:
        logger.error(f"Scraping error for {validated_url}: {str(e)}", exc_info=True)
        # Never expose internal error details in production
        return JSONResponse(
            status_code=500,
            content={"status": "error", "message": "Scraping failed. Please check the URL and try again."}
        )


@router.get("/scraper/api/data", response_class=JSONResponse)
async def get_portfolio_data():
    """Get saved portfolio data."""
    if not os.path.exists(PORTFOLIO_DATA_PATH):
        raise HTTPException(status_code=404, detail="No portfolio data found")

    with open(PORTFOLIO_DATA_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    return data


@router.get("/portfolio/", response_class=HTMLResponse)
async def render_portfolio(request: Request):
    """Render the portfolio page."""
    if not os.path.exists(PORTFOLIO_DATA_PATH):
        return templates.TemplateResponse("portfolio.html", {
            "request": request,
            "portfolio": None,
            "message": "No portfolio data available. Please scrape a website first."
        })

    with open(PORTFOLIO_DATA_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    return templates.TemplateResponse("portfolio.html", {
        "request": request,
        "portfolio": data
    })


@router.post("/scraper/api/load-demo", response_class=JSONResponse)
async def load_demo_data():
    """Load demo portfolio data for testing."""
    demo_data = {
        "name": "Alex Johnson",
        "title": "Full Stack Developer & UI/UX Designer",
        "about": "Passionate developer with 5+ years of experience building modern web applications. I specialize in React, Python, and cloud architecture. I love turning complex problems into simple, beautiful, and intuitive solutions.",
        "skills": [
            "Python", "JavaScript", "TypeScript", "React", "Next.js",
            "FastAPI", "Django", "Node.js", "PostgreSQL", "MongoDB",
            "Docker", "AWS", "GCP", "Git", "Figma", "Tailwind CSS"
        ],
        "projects": [
            {
                "title": "E-Commerce Platform",
                "description": "A full-featured e-commerce platform with real-time inventory management, payment processing, and admin dashboard.",
                "tech": ["React", "Node.js", "PostgreSQL", "Stripe"],
                "link": "https://github.com/example/ecommerce",
                "image": ""
            },
            {
                "title": "AI Content Generator",
                "description": "An AI-powered content generation tool that creates blog posts, social media content, and marketing copy.",
                "tech": ["Python", "FastAPI", "OpenAI", "React"],
                "link": "https://github.com/example/ai-content",
                "image": ""
            },
            {
                "title": "Task Management App",
                "description": "A collaborative task management application with real-time updates and team features.",
                "tech": ["Next.js", "TypeScript", "Prisma", "WebSocket"],
                "link": "https://github.com/example/taskapp",
                "image": ""
            },
            {
                "title": "Weather Dashboard",
                "description": "A beautiful weather dashboard showing forecasts for multiple cities with interactive charts.",
                "tech": ["React", "D3.js", "Weather API"],
                "link": "https://github.com/example/weather",
                "image": ""
            }
        ],
        "experience": [
            {
                "title": "Senior Full Stack Developer",
                "company": "TechCorp Inc.",
                "duration": "2022 - Present",
                "description": "Leading development of microservices architecture and mentoring junior developers.",
                "location": "San Francisco, CA"
            },
            {
                "title": "Full Stack Developer",
                "company": "StartupXYZ",
                "duration": "2020 - 2022",
                "description": "Built and maintained multiple web applications using React and Python.",
                "location": "Remote"
            },
            {
                "title": "Junior Developer",
                "company": "WebAgency",
                "duration": "2019 - 2020",
                "description": "Developed responsive websites and web applications for various clients.",
                "location": "New York, NY"
            }
        ],
        "education": [
            {
                "degree": "B.S. Computer Science",
                "institution": "University of California",
                "year": "2019",
                "description": "Graduated with honors. Focus on software engineering and algorithms."
            }
        ],
        "social_links": {
            "github": "https://github.com/alexjohnson",
            "linkedin": "https://linkedin.com/in/alexjohnson",
            "twitter": "https://twitter.com/alexjohnson",
            "other": ["https://stackoverflow.com/users/alexjohnson"]
        },
        "contact": {
            "email": "alex@example.com",
            "phone": "",
            "location": "San Francisco, CA",
            "website": "https://alexjohnson.dev"
        },
        "scraped_at": "2024-01-15T10:30:00",
        "source_url": "https://alexjohnson.dev"
    }

    with open(PORTFOLIO_DATA_PATH, "w", encoding="utf-8") as f:
        json.dump(demo_data, f, indent=2, ensure_ascii=False)

    return {"status": "success", "message": "Demo data loaded", "data": demo_data}