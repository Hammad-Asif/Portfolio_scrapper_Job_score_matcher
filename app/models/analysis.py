from sqlalchemy import Column, Integer, Text, DateTime, Float
from sqlalchemy.sql import func
from ..core.database import Base


class Analysis(Base):
    __tablename__ = "analysis"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    input_type = Column(Text, nullable=False)  # "sentiment_analysis" or other types
    input_data = Column(Text, nullable=False)  # Job description or other input
    output_json = Column(Text, nullable=True)  # LLM response/output
    
    # New fields for sentiment analysis
    portfolio_data = Column(Text, nullable=True)  # Stored portfolio JSON data
    job_description = Column(Text, nullable=True)  # Job description text
    sentiment_result = Column(Text, nullable=True)  # Sentiment analysis result JSON
    match_score = Column(Float, nullable=True)  # Overall match score (0-100)
    portfolio_score = Column(Text, nullable=True)  # Portfolio scoring details JSON
    job_description_score = Column(Text, nullable=True)  # Job description scoring JSON
    portfolio_url = Column(Text, nullable=True)  # Source portfolio URL
    
    created_at = Column(DateTime, server_default=func.now())