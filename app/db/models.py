"""SQLAlchemy database models"""
from sqlalchemy import Column, String, Boolean, DateTime, Integer, ForeignKey, Enum
from datetime import datetime
import enum
from .base import Base


class ExperimentStatus(enum.Enum):
    """Experiment status enumeration
    
    Using enum to ensure type safety and prevent typos in status values.
    Considered adding CANCELLED status but keeping it simple for now.
    """
    PENDING = "pending"
    ACTIVE = "active"
    COMPLETED = "completed"


class Experiment(Base):
    """Store A/B testing experiment metadata
    
    Store both winner_variant and winner_phrase for clarity.
    Could derive winner_phrase from variant, but this makes queries easier.
    """
    __tablename__ = "experiments"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String, nullable=False)
    variant_a_phrase = Column(String, nullable=False)  # Current champion phrase
    variant_b_phrase = Column(String, nullable=False)  # New phrase to test
    status = Column(Enum(ExperimentStatus), default=ExperimentStatus.PENDING, nullable=False)
    target_runs = Column(Integer, nullable=False, default=100)
    created_at = Column(DateTime, default=datetime.now, nullable=False)
    completed_at = Column(DateTime, nullable=True)
    winner_variant = Column(String, nullable=True)  # 'A' or 'B'
    winner_phrase = Column(String, nullable=True)  # The actual winning phrase
    
    def __repr__(self) -> str:
        return f"<Experiment(id={self.id}, name={self.name}, status={self.status.value})>"


class ChampionPhrase(Base):
    """Store the current champion affirmation phrase"""
    __tablename__ = "champion_phrase"
    
    id = Column(Integer, primary_key=True, default=1)  # Always ID=1 (singleton)
    phrase = Column(String, nullable=False)
    updated_at = Column(DateTime, default=datetime.now, nullable=False)
    
    def __repr__(self) -> str:
        return f"<ChampionPhrase(phrase={self.phrase})>"


class AffirmationResult(Base):
    """Store ferret affirmation results"""
    __tablename__ = "affirmation_results"
    
    affirmation_id = Column(String, primary_key=True, index=True)
    words_of_affirmation = Column(String, nullable=False)
    joy_sparked = Column(Boolean, nullable=False)
    created_at = Column(DateTime, default=datetime.now, nullable=False)
    callback_received_at = Column(DateTime, nullable=True)
    
    # A/B Testing fields - nullable for backward compatibility with existing data
    experiment_id = Column(Integer, ForeignKey("experiments.id"), nullable=True, index=True)
    variant_used = Column(String, nullable=True)  # 'A' or 'B'
    
    def __repr__(self) -> str:
        return f"<AffirmationResult(id={self.affirmation_id}, joy={self.joy_sparked}, variant={self.variant_used})>"

