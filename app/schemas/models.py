"""Pydantic models for request/response validation"""
from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional
from enum import Enum


class Message(BaseModel):
    """Generic message response"""
    message: str
    timestamp: datetime = Field(default_factory=datetime.now)


class ChampionPhraseResponse(BaseModel):
    """Current champion phrase"""
    phrase: str
    updated_at: datetime
    
    class Config:
        from_attributes = True


class AffirmationResponse(BaseModel):
    """Response when affirmation is shared with ferrets"""
    affirmation_id: str = Field(..., description="Unique affirmation identifier")
    message: str = Field(..., description="Status message")


class FerretJoyResult(BaseModel):
    """Response from Spark API indicating if ferrets felt joy"""
    joy_sparked: bool


class WebhookCallback(BaseModel):
    """Webhook callback payload with ferret joy result"""
    affirmation_id: str = Field(..., description="Affirmation identifier")
    joy_sparked: bool = Field(..., description="Whether the words sparked joy in our fickle ferrets")
    timestamp: datetime = Field(default_factory=datetime.now)


class AffirmationHistoryItem(BaseModel):
    """History item for affirmations stored in database"""
    affirmation_id: str = Field(..., description="Unique affirmation identifier")
    words_of_affirmation: str = Field(..., description="The words shared with the ferrets")
    joy_sparked: bool = Field(..., description="Whether joy was sparked")
    created_at: datetime = Field(..., description="When the affirmation was created")
    callback_received_at: datetime | None = Field(None, description="When the callback was received")
    
    # A/B Testing fields
    experiment_id: Optional[int] = Field(None, description="ID of the experiment this affirmation belongs to")
    variant_used: Optional[str] = Field(None, description="Variant used ('A' or 'B')")
    
    class Config:
        from_attributes = True  # Enables compatibility with SQLAlchemy models


# Pydantic schemas for A/B testing experiments

class ExperimentStatus(str, Enum):
    """Experiment status enumeration"""
    PENDING = "pending"
    ACTIVE = "active"
    COMPLETED = "completed"


class ExperimentCreate(BaseModel):
    """Request model for creating a new experiment"""
    name: str = Field(..., description="Name of the experiment")
    variant_b_phrase: str = Field(..., description="New phrase to test against current champion")
    target_runs: int = Field(default=100, description="Number of affirmations to run for this experiment")


class ExperimentResponse(BaseModel):
    """Response model for experiment details"""
    id: int = Field(..., description="Unique experiment identifier")
    name: str = Field(..., description="Name of the experiment")
    variant_a_phrase: str = Field(..., description="Current champion phrase (variant A)")
    variant_b_phrase: str = Field(..., description="New phrase being tested (variant B)")
    status: ExperimentStatus = Field(..., description="Current status of the experiment")
    target_runs: int = Field(..., description="Target number of affirmations to run")
    created_at: datetime = Field(..., description="When the experiment was created")
    completed_at: Optional[datetime] = Field(None, description="When the experiment was completed")
    winner_variant: Optional[str] = Field(None, description="Winning variant ('A' or 'B')")
    winner_phrase: Optional[str] = Field(None, description="The actual winning phrase")
    
    class Config:
        from_attributes = True


class ExperimentSummary(BaseModel):
    """Summary model for experiment lists"""
    id: int = Field(..., description="Unique experiment identifier")
    name: str = Field(..., description="Name of the experiment")
    status: ExperimentStatus = Field(..., description="Current status of the experiment")
    created_at: datetime = Field(..., description="When the experiment was created")
    completed_at: Optional[datetime] = Field(None, description="When the experiment was completed")
    winner_phrase: Optional[str] = Field(None, description="The winning phrase if completed")
    
    class Config:
        from_attributes = True


class VariantResults(BaseModel):
    """Results for a specific variant in an experiment"""
    variant: str = Field(..., description="Variant identifier ('A' or 'B')")
    phrase: str = Field(..., description="The phrase used for this variant")
    total_runs: int = Field(..., description="Total number of affirmations run")
    successful_runs: int = Field(..., description="Number of affirmations that sparked joy")
    win_rate: float = Field(..., description="Win rate (successful_runs / total_runs)")


class ExperimentResults(BaseModel):
    """Detailed results and analysis for an experiment"""
    experiment_id: int = Field(..., description="Experiment identifier")
    experiment_name: str = Field(..., description="Name of the experiment")
    status: ExperimentStatus = Field(..., description="Current status")
    target_runs: int = Field(..., description="Target number of runs")
    total_completed_runs: int = Field(..., description="Total completed affirmations")
    
    variant_a_results: VariantResults = Field(..., description="Results for variant A")
    variant_b_results: VariantResults = Field(..., description="Results for variant B")
    
    winner_variant: Optional[str] = Field(None, description="Winning variant ('A' or 'B')")
    winner_phrase: Optional[str] = Field(None, description="The winning phrase")
    is_complete: bool = Field(..., description="Whether the experiment has reached target runs")
    
    class Config:
        from_attributes = True

