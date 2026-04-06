import json
import os
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from typing import List
from ..core.database import get_db
from ..schemas.analysis import AnalysisCreate, AnalysisUpdate, AnalysisResponse, SentimentAnalysisRequest, SentimentAnalysisResponse
from ..services import analysis_service

router = APIRouter(prefix="/analysis", tags=["analysis"])

templates = Jinja2Templates(directory=os.path.join(os.path.dirname(os.path.dirname(__file__)), "templates"))


@router.get("/", response_class=HTMLResponse)
async def analysis_page(request: Request):
    """Render the analysis page with job description input and analysis history."""
    return templates.TemplateResponse("analysis.html", {"request": request})


@router.get("/api/history", response_model=List[dict])
async def get_analysis_history(skip: int = 0, limit: int = 50, db: Session = Depends(get_db)):
    """Get list of all past analyses."""
    analyses = analysis_service.get_all_analyses(db, skip=skip, limit=limit)
    result = []
    for a in analyses:
        result.append({
            "id": a.id,
            "input_type": a.input_type,
            "match_score": a.match_score,
            "portfolio_url": a.portfolio_url,
            "created_at": a.created_at.isoformat() if a.created_at else None
        })
    return result


@router.get("/api/{analysis_id}", response_model=dict)
async def get_analysis_detail(analysis_id: int, db: Session = Depends(get_db)):
    """Get detailed analysis by ID."""
    analysis = analysis_service.get_analysis(db, analysis_id)
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis not found")
    
    sentiment_result = None
    if analysis.sentiment_result:
        try:
            sentiment_result = json.loads(analysis.sentiment_result)
        except json.JSONDecodeError:
            sentiment_result = analysis.sentiment_result
    
    portfolio_data = None
    if analysis.portfolio_data:
        try:
            portfolio_data = json.loads(analysis.portfolio_data)
        except json.JSONDecodeError:
            portfolio_data = analysis.portfolio_data
    
    portfolio_score = None
    if analysis.portfolio_score:
        try:
            portfolio_score = json.loads(analysis.portfolio_score)
        except json.JSONDecodeError:
            portfolio_score = analysis.portfolio_score
    
    job_description_score = None
    if analysis.job_description_score:
        try:
            job_description_score = json.loads(analysis.job_description_score)
        except json.JSONDecodeError:
            job_description_score = analysis.job_description_score
    
    return {
        "id": analysis.id,
        "input_type": analysis.input_type,
        "job_description": analysis.job_description,
        "portfolio_url": analysis.portfolio_url,
        "match_score": analysis.match_score,
        "sentiment_result": sentiment_result,
        "portfolio_score": portfolio_score,
        "job_description_score": job_description_score,
        "portfolio_data": portfolio_data,
        "created_at": analysis.created_at.isoformat() if analysis.created_at else None
    }


@router.delete("/api/{analysis_id}", status_code=204)
async def delete_analysis(analysis_id: int, db: Session = Depends(get_db)):
    """Delete an analysis by ID."""
    success = analysis_service.delete_analysis(db, analysis_id)
    if not success:
        raise HTTPException(status_code=404, detail="Analysis not found")
    return None


@router.post("/api/sentiment", response_model=dict)
async def analyze_sentiment(request: SentimentAnalysisRequest, db: Session = Depends(get_db)):
    """
    Run sentiment analysis on portfolio data against a job description.
    Returns the analysis result with scores, strengths, gaps, and recommendations.
    """
    try:
        result = analysis_service.run_sentiment_analysis(db, request)
        if result.get("status") == "error":
            raise HTTPException(status_code=500, detail=result.get("message", "Analysis failed"))
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Analysis error: {str(e)}")


@router.post("/", response_model=AnalysisResponse, status_code=201)
async def create_analysis(analysis: AnalysisCreate, db: Session = Depends(get_db)):
    """Create a new analysis entry (legacy endpoint)."""
    return analysis_service.create_analysis(db, analysis)


@router.get("/{analysis_id}", response_model=AnalysisResponse)
async def get_analysis(analysis_id: int, db: Session = Depends(get_db)):
    """Get analysis by ID (legacy endpoint)."""
    analysis = analysis_service.get_analysis(db, analysis_id)
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis not found")
    return analysis


@router.put("/{analysis_id}", response_model=AnalysisResponse)
async def update_analysis(analysis_id: int, analysis: AnalysisUpdate, db: Session = Depends(get_db)):
    """Update an analysis (legacy endpoint)."""
    updated_analysis = analysis_service.update_analysis(db, analysis_id, analysis)
    if not updated_analysis:
        raise HTTPException(status_code=404, detail="Analysis not found")
    return updated_analysis


@router.delete("/{analysis_id}", status_code=204)
async def delete_analysis_legacy(analysis_id: int, db: Session = Depends(get_db)):
    """Delete an analysis (legacy endpoint)."""
    success = analysis_service.delete_analysis(db, analysis_id)
    if not success:
        raise HTTPException(status_code=404, detail="Analysis not found")
    return None