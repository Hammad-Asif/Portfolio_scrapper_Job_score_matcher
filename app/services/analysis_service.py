from sqlalchemy.orm import Session
from ..models.analysis import Analysis
from ..schemas.analysis import AnalysisCreate, AnalysisUpdate, SentimentAnalysisRequest
from .llm_service import llm_service
from typing import List, Optional
import json


def create_analysis(db: Session, analysis: AnalysisCreate) -> Analysis:
    db_analysis = Analysis(
        input_type=analysis.input_type,
        input_data=analysis.input_data,
        output_json=analysis.output_json
    )
    db.add(db_analysis)
    db.commit()
    db.refresh(db_analysis)
    return db_analysis


def get_analysis(db: Session, analysis_id: int) -> Optional[Analysis]:
    return db.query(Analysis).filter(Analysis.id == analysis_id).first()


def get_all_analyses(db: Session, skip: int = 0, limit: int = 100) -> List[Analysis]:
    return db.query(Analysis).order_by(Analysis.id.desc()).offset(skip).limit(limit).all()


def update_analysis(db: Session, analysis_id: int, analysis: AnalysisUpdate) -> Optional[Analysis]:
    db_analysis = db.query(Analysis).filter(Analysis.id == analysis_id).first()
    if not db_analysis:
        return None
    
    update_data = analysis.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(db_analysis, key, value)
    
    db.commit()
    db.refresh(db_analysis)
    return db_analysis


def delete_analysis(db: Session, analysis_id: int) -> bool:
    db_analysis = db.query(Analysis).filter(Analysis.id == analysis_id).first()
    if not db_analysis:
        return False
    
    db.delete(db_analysis)
    db.commit()
    return True


def run_sentiment_analysis(db: Session, request: SentimentAnalysisRequest) -> dict:
    """
    Run sentiment analysis comparing portfolio data against job description.
    Stores the result in the database and returns the analysis.
    """
    # Call LLM service for analysis (pass model if specified)
    result = llm_service.analyze_sentiment(
        portfolio_data=request.portfolio_data,
        job_description=request.job_description,
        model=request.model
    )

    # Check for errors
    if "error" in result:
        return {"status": "error", "message": result.get("error", "Unknown error")}
    if "parse_error" in result:
        return {"status": "error", "message": result.get("parse_error", "Could not parse LLM response")}

    # Extract scores
    match_score = result.get("match_score")
    portfolio_score = json.dumps(result.get("portfolio_score", {}))
    job_description_score = json.dumps(result.get("job_description_score", {}))
    sentiment_result = json.dumps(result)

    # Store in database
    db_analysis = Analysis(
        input_type="sentiment_analysis",
        input_data=request.job_description,
        portfolio_data=json.dumps(request.portfolio_data),
        job_description=request.job_description,
        sentiment_result=sentiment_result,
        match_score=float(match_score) if match_score else None,
        portfolio_score=portfolio_score,
        job_description_score=job_description_score,
        portfolio_url=request.portfolio_url,
        output_json=sentiment_result
    )
    db.add(db_analysis)
    db.commit()
    db.refresh(db_analysis)

    return {
        "status": "success",
        "id": db_analysis.id,
        "analysis": result,
        "created_at": db_analysis.created_at.isoformat()
    }