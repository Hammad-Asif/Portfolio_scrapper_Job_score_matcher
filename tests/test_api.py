"""Tests for API endpoints."""
import pytest
from fastapi.testclient import TestClient


class TestHealthEndpoint:
    """Test health check endpoints."""

    def test_health_check(self, client):
        """Health endpoint should return healthy status."""
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert "status" in data

    def test_root_redirects(self, client):
        """Root endpoint should redirect to scraper."""
        response = client.get("/", follow_redirects=False)
        assert response.status_code in [302, 307]


class TestScraperEndpoints:
    """Test scraper API endpoints."""

    def test_scraper_page(self, client):
        """Scraper page should return HTML."""
        response = client.get("/scraper/")
        assert response.status_code == 200
        assert "text/html" in response.headers.get("content-type", "")

    def test_scrape_invalid_url(self, client):
        """Scraping with invalid URL should fail."""
        response = client.post("/scraper/api/scrape", json={"url": "not-a-url"})
        assert response.status_code == 400
        data = response.json()
        assert data["status"] == "error"

    def test_scrape_localhost_blocked(self, client):
        """Scraping localhost should be blocked."""
        response = client.post("/scraper/api/scrape", json={"url": "http://localhost:8080"})
        assert response.status_code == 400
        data = response.json()
        assert data["status"] == "error"

    def test_scrape_private_ip_blocked(self, client):
        """Scraping private IPs should be blocked."""
        response = client.post("/scraper/api/scrape", json={"url": "http://192.168.1.1"})
        assert response.status_code == 400
        data = response.json()
        assert data["status"] == "error"

    def test_load_demo_data(self, client):
        """Demo data should load successfully."""
        response = client.post("/scraper/api/load-demo")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

    def test_get_portfolio_data_after_demo(self, client):
        """Should return portfolio data after loading demo."""
        # Load demo data first
        client.post("/scraper/api/load-demo")
        
        response = client.get("/scraper/api/data")
        assert response.status_code == 200
        data = response.json()
        assert "name" in data

    def test_get_scraping_status(self, client):
        """Should return scraping status."""
        # Load demo data first
        client.post("/scraper/api/load-demo")
        
        response = client.get("/scraper/api/status")
        assert response.status_code == 200
        data = response.json()
        assert "has_data" in data
        assert data["has_data"] == True


class TestAnalysisEndpoints:
    """Test analysis API endpoints."""

    def test_analysis_page(self, client):
        """Analysis page should return HTML."""
        response = client.get("/analysis/")
        assert response.status_code == 200
        assert "text/html" in response.headers.get("content-type", "")

    def test_get_empty_analysis_history(self, client):
        """Should return empty list when no analyses exist."""
        response = client.get("/analysis/api/history")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)

    def test_get_nonexistent_analysis(self, client):
        """Should return 404 for nonexistent analysis."""
        response = client.get("/analysis/api/99999")
        assert response.status_code == 404


class TestCORS:
    """Test CORS configuration."""

    def test_cors_headers(self, client):
        """CORS headers should be present."""
        response = client.options(
            "/health",
            headers={"Origin": "http://localhost:3000"}
        )
        # CORS preflight should succeed
        assert response.status_code in [200, 204]