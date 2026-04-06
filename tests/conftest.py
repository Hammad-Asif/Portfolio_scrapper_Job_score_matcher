"""Pytest configuration and fixtures."""
import pytest
import os
import tempfile
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Set test environment variables before importing app
os.environ["ENVIRONMENT"] = "testing"
os.environ["DEBUG"] = "True"
os.environ["SECRET_KEY"] = "test-secret-key-for-testing"
os.environ["DATABASE_URL"] = "sqlite:///./test_content_api.db"


@pytest.fixture(scope="session")
def test_db():
    """Create a test database."""
    from app.core.database import Base, engine
    
    # Create all tables
    Base.metadata.create_all(bind=engine)
    
    yield
    
    # Cleanup
    Base.metadata.drop_all(bind=engine)
    
    # Remove test database file
    if os.path.exists("test_content_api.db"):
        os.remove("test_content_api.db")


@pytest.fixture
def client(test_db):
    """Create a test client."""
    from app.main import app
    
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def demo_portfolio_data():
    """Sample portfolio data for testing."""
    return {
        "name": "Test User",
        "title": "Software Developer",
        "about": "Experienced developer with Python and JavaScript skills.",
        "skills": ["Python", "JavaScript", "React", "FastAPI"],
        "projects": [
            {
                "title": "Test Project",
                "description": "A test project",
                "tech": ["Python", "FastAPI"],
                "link": "https://github.com/test/project",
                "image": ""
            }
        ],
        "experience": [
            {
                "title": "Developer",
                "company": "Test Corp",
                "duration": "2020 - Present",
                "location": "Remote",
                "description": "Developing web applications"
            }
        ],
        "education": [
            {
                "degree": "B.S. Computer Science",
                "institution": "Test University",
                "year": "2020",
                "description": ""
            }
        ],
        "social_links": {
            "github": "https://github.com/testuser",
            "linkedin": "https://linkedin.com/in/testuser",
            "twitter": "",
            "other": []
        },
        "contact": {
            "email": "test@example.com",
            "phone": ""
        }
    }