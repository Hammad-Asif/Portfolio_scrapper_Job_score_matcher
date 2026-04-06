from pydantic import BaseModel, Field
from typing import List, Dict, Optional
from datetime import datetime


class ProjectSchema(BaseModel):
    title: str = ""
    description: str = ""
    tech: List[str] = []
    link: str = ""
    image: str = ""


class ExperienceSchema(BaseModel):
    title: str = ""
    company: str = ""
    duration: str = ""
    description: str = ""
    location: str = ""


class EducationSchema(BaseModel):
    degree: str = ""
    institution: str = ""
    year: str = ""
    description: str = ""


class SocialLinksSchema(BaseModel):
    github: str = ""
    linkedin: str = ""
    twitter: str = ""
    other: List[str] = []


class ContactSchema(BaseModel):
    email: str = ""
    phone: str = ""
    location: str = ""
    website: str = ""


class PortfolioDataSchema(BaseModel):
    name: str = ""
    title: str = ""
    about: str = ""
    skills: List[str] = []
    projects: List[ProjectSchema] = []
    experience: List[ExperienceSchema] = []
    education: List[EducationSchema] = []
    social_links: SocialLinksSchema = SocialLinksSchema()
    contact: ContactSchema = ContactSchema()
    scraped_at: Optional[str] = None
    source_url: Optional[str] = None


class ScrapingRequestSchema(BaseModel):
    url: str
    wait_time: int = Field(default=5, ge=1, le=30)
    max_scrolls: int = Field(default=20, ge=1, le=100)


class ScrapingStatusSchema(BaseModel):
    status: str
    message: str
    progress: int = 0
    data: Optional[PortfolioDataSchema] = None