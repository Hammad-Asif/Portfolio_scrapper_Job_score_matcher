"""
Independent LLM Service for portfolio parsing and sentiment analysis.
Uses OpenRouter API to interact with various LLM models.
"""

import os
import json
import re
import time
import requests
from typing import Optional


class LLMService:
    """Centralized service for all LLM interactions via OpenRouter."""

    def __init__(self):
        self.api_key = os.environ.get("OPENROUTER_API_KEY")
        self.model = os.environ.get("OPENROUTER_AI_MODEL", "qwen/qwen3.6-plus:free")
        self.base_url = "https://openrouter.ai/api/v1/chat/completions"

        if not self.api_key:
            raise ValueError("OPENROUTER_API_KEY not found in environment variables")

    def _call_llm(self, prompt: str, model: str = None, max_tokens: int = 4096, temperature: float = 0, retries: int = 3) -> Optional[str]:
        """
        Core method to call OpenRouter API with rate limiting retry logic.
        Returns the raw text response or None on failure.
        
        Args:
            prompt: The prompt to send to the LLM
            model: Optional model override (uses default from config if not provided)
            max_tokens: Maximum tokens in response
            temperature: Temperature for response generation (0-1)
            retries: Number of retry attempts for rate limiting
        """
        # Use passed model or fall back to default
        model_to_use = model or self.model
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "http://localhost:8000/",
            "X-Title": "Portfolio Scraper & Analyzer",
        }

        payload = {
            "model": model_to_use,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
            "temperature": temperature,
        }

        for attempt in range(retries):
            try:
                response = requests.post(self.base_url, headers=headers, json=payload, timeout=120)
                
                # Handle rate limiting (429 Too Many Requests)
                if response.status_code == 429:
                    wait = 60 * (attempt + 1)   # wait 60s, 120s, 180s
                    print(f"Rate limited. Waiting {wait}s before retry {attempt+1}/{retries}...")
                    time.sleep(wait)
                    continue
                
                response.raise_for_status()
                data = response.json()

                if "error" in data:
                    raise Exception(f"OpenRouter error: {data['error'].get('message', 'Unknown error')}")

                return data["choices"][0]["message"]["content"].strip()

            except requests.exceptions.Timeout:
                if attempt < retries - 1:
                    wait = 30 * (attempt + 1)
                    print(f"Request timed out. Waiting {wait}s before retry {attempt+1}/{retries}...")
                    time.sleep(wait)
                    continue
                raise Exception("LLM request timed out (120s). Try a faster model.")
            except requests.exceptions.RequestException as e:
                if attempt < retries - 1:
                    wait = 30 * (attempt + 1)
                    print(f"Request failed: {e}. Waiting {wait}s before retry {attempt+1}/{retries}...")
                    time.sleep(wait)
                    continue
                raise Exception(f"HTTP error: {e}")
        
        raise Exception(f"LLM request failed after {retries} retries due to rate limiting")

    def _parse_json_response(self, reply: str) -> dict:
        """Parse JSON from LLM response, handling markdown code fences."""
        # Strip markdown code fences
        reply = re.sub(r'^```(?:json)?\s*', '', reply)
        reply = re.sub(r'\s*```$', '', reply)

        try:
            return json.loads(reply)
        except json.JSONDecodeError:
            # Try to extract the first {...} block
            match = re.search(r'\{.*\}', reply, re.DOTALL)
            if match:
                try:
                    return json.loads(match.group())
                except Exception:
                    pass
            return {"parse_error": "Could not decode JSON from LLM response", "raw_response": reply}

    def parse_portfolio_data(self, raw_text: str, links: list = None, model: str = None) -> dict:
        """
        Parse raw portfolio website text into structured JSON.
        Returns structured data with name, skills, projects, experience, etc.
        
        Args:
            raw_text: Raw text extracted from portfolio website
            links: List of links found on the page
            model: Optional model override (uses default if not provided)
        """
        link_summary = ""
        if links:
            link_summary = "\n".join(
                f"  {l.get('text', '')[:60]} -> {l.get('href', '')[:120]}"
                for l in links
                if l.get("text") and l.get("href")
            )[:2000]

        prompt = f"""You are a data extraction assistant. Below is the complete visible text of a portfolio website, followed by its links.

Extract all available information and return ONLY a valid JSON object with exactly these keys (no markdown, no explanation):

{{
  "name": "full name of the person",
  "title": "job title or professional role",
  "about": "biography or about section text",
  "skills": ["skill1", "skill2"],
  "projects": [
    {{
      "title": "",
      "description": "",
      "tech": ["tech1"],
      "link": "",
      "image": ""
    }}
  ],
  "experience": [
    {{
      "title": "job title",
      "company": "",
      "duration": "e.g. 2020 - 2023",
      "location": "",
      "description": ""
    }}
  ],
  "education": [
    {{
      "degree": "",
      "institution": "",
      "year": "",
      "description": ""
    }}
  ],
  "social_links": {{
    "github": "",
    "linkedin": "",
    "twitter": "",
    "other": []
  }},
  "contact": {{
    "email": "",
    "phone": ""
  }}
}}

Rules:
- Return ONLY the raw JSON object. No ```json fences, no extra text.
- Use "" for missing strings, [] for missing arrays.
- Extract ALL projects, experience, and education entries you find.
- Content may be spread across tabs — consolidate everything.
- Use the links list to find GitHub, LinkedIn, Twitter URLs.
- Deduplicate entries that appear more than once.

--- WEBSITE TEXT ---
{raw_text}

--- LINKS ON PAGE ---
{link_summary}
"""

        reply = self._call_llm(prompt, model=model)
        if reply is None:
            return {"error": "No response from LLM"}
        return self._parse_json_response(reply)

    def analyze_sentiment(self, portfolio_data: dict, job_description: str, model: str = None) -> dict:
        """
        Analyze how well a portfolio matches a job description.
        Returns sentiment analysis with detailed scoring.
        
        Args:
            portfolio_data: Structured portfolio data as dict
            job_description: Job description text to compare against
            model: Optional model override (uses default if not provided)
        """
        portfolio_json = json.dumps(portfolio_data, indent=2) if isinstance(portfolio_data, dict) else portfolio_data

        prompt = f"""You are an expert technical recruiter and career analyst. Analyze the following portfolio data against the job description and provide a detailed assessment.

Return ONLY a valid JSON object with exactly these keys (no markdown, no explanation):

{{
  "overall_sentiment": "positive|neutral|negative",
  "match_score": 75,
  "portfolio_score": {{
    "skills_match": 80,
    "experience_match": 70,
    "projects_match": 65,
    "education_match": 85,
    "overall": 75
  }},
  "job_description_score": {{
    "clarity": 90,
    "specificity": 80,
    "realistic": 85,
    "overall": 85
  }},
  "strengths": ["Strong Python skills", "Experience with FastAPI"],
  "gaps": ["Missing Docker experience", "No cloud deployment mentioned"],
  "recommendations": ["Learn Docker basics", "Add cloud projects"],
  "summary": "Brief 2-3 sentence summary of the candidate's fit"
}}

Rules:
- All scores should be 0-100
- overall match_score should be a weighted average of portfolio_score categories
- strengths: list of things the candidate does well that match the job
- gaps: list of missing or weak areas compared to job requirements
- recommendations: actionable suggestions to improve fit
- summary: concise 2-3 sentence assessment
- Return ONLY the raw JSON object. No ```json fences, no extra text.

--- PORTFOLIO DATA ---
{portfolio_json}

--- JOB DESCRIPTION ---
{job_description}
"""

        reply = self._call_llm(prompt, model=model)
        if reply is None:
            return {"error": "No response from LLM"}
        return self._parse_json_response(reply)


# Singleton instance
llm_service = LLMService()