from pydantic import BaseModel
from typing import Optional, Dict, List, Any
from datetime import datetime


class AnalysisBase(BaseModel):
    input_type: str
    input_data: str
    output_json: Optional[str] = None


class AnalysisCreate(AnalysisBase):
    pass


class AnalysisUpdate(BaseModel):
    input_type: Optional[str] = None
    input_data: Optional[str] = None
    output_json: Optional[str] = None


class AnalysisResponse(AnalysisBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True


# Sentiment Analysis Schemas

class PortfolioScore(BaseModel):
    skills_match: Optional[int] = None
    experience_match: Optional[int] = None
    projects_match: Optional[int] = None
    education_match: Optional[int] = None
    overall: Optional[int] = None


class JobDescriptionScore(BaseModel):
    clarity: Optional[int] = None
    specificity: Optional[int] = None
    realistic: Optional[int] = None
    overall: Optional[int] = None


class SentimentAnalysisResult(BaseModel):
    overall_sentiment: Optional[str] = None
    match_score: Optional[int] = None
    portfolio_score: Optional[PortfolioScore] = None
    job_description_score: Optional[JobDescriptionScore] = None
    strengths: Optional[List[str]] = None
    gaps: Optional[List[str]] = None
    recommendations: Optional[List[str]] = None
    summary: Optional[str] = None


class SentimentAnalysisRequest(BaseModel):
    portfolio_data: Dict[str, Any]  # The scraped portfolio JSON
    job_description: str  # The job description text
    portfolio_url: Optional[str] = None  # Optional source URL
    model: Optional[str] = None  # Optional: specify a different model for analysis


class SentimentAnalysisResponse(BaseModel):
    id: int
    input_type: str
    job_description: str
    portfolio_url: Optional[str] = None
    match_score: Optional[float] = None
    sentiment_result: Optional[SentimentAnalysisResult] = None
    created_at: datetime

    class Config:
        from_attributes = True


class AnalysisListItem(BaseModel):
    id: int
    input_type: str
    match_score: Optional[float] = None
    portfolio_url: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True