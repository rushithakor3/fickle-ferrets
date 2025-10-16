"""Service for processing ferret affirmations and interactions"""
import httpx
import asyncio
import random
from datetime import datetime
from sqlalchemy.orm import Session
from typing import Optional, Tuple

from ..db.models import AffirmationResult, Experiment, ChampionPhrase, ExperimentStatus
from ..db.session import SessionLocal


def create_affirmation_record(affirmation_id: str, words_of_affirmation: str, experiment_id: Optional[int] = None, variant_used: Optional[str] = None) -> None:
    """Create initial database record for new affirmation"""
    db = SessionLocal()
    try:
        # Create a temporary record with joy_sparked=False (will be updated later)
        db_affirmation = AffirmationResult(
            affirmation_id=affirmation_id,
            words_of_affirmation=words_of_affirmation,
            joy_sparked=False,  # Placeholder, will be updated
            created_at=datetime.now(),
            experiment_id=experiment_id,
            variant_used=variant_used
        )
        db.add(db_affirmation)
        db.commit()
        print(f"[DATABASE] 💾 Created affirmation record: {affirmation_id} (experiment={experiment_id}, variant={variant_used})")
    except Exception as e:
        print(f"[DATABASE] ❌ Error creating affirmation record: {e}")
        db.rollback()
    finally:
        db.close()


def update_affirmation_result(affirmation_id: str, joy_sparked: bool) -> None:
    """Update affirmation record with ferret reaction result"""
    db = SessionLocal()
    try:
        db_affirmation = db.query(AffirmationResult).filter(
            AffirmationResult.affirmation_id == affirmation_id
        ).first()
        
        if db_affirmation:
            db_affirmation.joy_sparked = joy_sparked
            db_affirmation.callback_received_at = datetime.now()
            db.commit()
            print(f"[DATABASE] 💾 Updated affirmation result: {affirmation_id} (joy={joy_sparked})")
            
            # Check if this affirmation belongs to an active experiment
            if db_affirmation.experiment_id:
                check_and_complete_experiment(db, db_affirmation.experiment_id)
        else:
            print(f"[DATABASE] ⚠️  Affirmation not found: {affirmation_id}")
    except Exception as e:
        print(f"[DATABASE] ❌ Error updating affirmation result: {e}")
        db.rollback()
    finally:
        db.close()


async def process_affirmation_and_callback(affirmation_id: str, words_of_affirmation: str, webhook_url: str) -> None:
    """Background task that shares words with ferrets, waits for their reaction, then posts to webhook"""
    try:
        # Share words with the fickle ferrets
        async with httpx.AsyncClient() as client:
            print(f"[FERRETS] 🦦 Sharing affirmation {affirmation_id} with our fickle ferrets...")
            response = await client.post(
                "https://spark-joy.local-services.workers.dev/spark",
                json={"input": words_of_affirmation},
                headers={"Content-Type": "application/json"}
            )
            ferret_joy = response.json()["result"]
            
            # Ferrets are thinking... (they're very fickle and take their time)
            delay = random.uniform(0.0, 1.0)
            print(f"[FERRETS] 🤔 Ferrets are contemplating... ({delay:.2f} seconds)")
            await asyncio.sleep(delay)
            
            # Post ferret reaction to our webhook endpoint
            callback_payload = {
                "affirmation_id": affirmation_id,
                "joy_sparked": ferret_joy,
                "timestamp": datetime.now().isoformat()
            }
            print(f"[FERRETS] 📢 Posting ferret reaction to webhook...")
            await client.post(webhook_url, json=callback_payload)
            print(f"[FERRETS] {'✨ Ferrets sparked with joy!' if ferret_joy else '😔 Ferrets remain unimpressed.'} (ID: {affirmation_id})")
    except Exception as e:
        print(f"[FERRETS] ❌ Error processing affirmation {affirmation_id}: {e}")


# Experiment-related service functions

def get_active_experiment(db: Session) -> Optional[Experiment]:
    """Get the currently active experiment"""
    return db.query(Experiment).filter(Experiment.status == ExperimentStatus.ACTIVE).first()


def get_current_champion_phrase(db: Session) -> str:
    """Get the current champion phrase"""
    champion = db.query(ChampionPhrase).filter(ChampionPhrase.id == 1).first()
    return champion.phrase if champion else "Whoosa good ferret!"


def create_experiment(db: Session, name: str, variant_b_phrase: str, target_runs: int = 100) -> Experiment:
    """Create a new experiment with auto-activation if no active experiment exists
    
    Only one experiment can be active at a time to avoid confusion.
    This simplifies the A/B testing logic significantly.
    """
    # Check if there's already an active experiment
    active_experiment = get_active_experiment(db)
    if active_experiment:
        raise ValueError(f"Experiment '{active_experiment.name}' is already active. Only one experiment can be active at a time.")
    
    # Get current champion phrase for variant A - this is always the current best phrase
    variant_a_phrase = get_current_champion_phrase(db)
    
    # Create new experiment
    experiment = Experiment(
        name=name,
        variant_a_phrase=variant_a_phrase,
        variant_b_phrase=variant_b_phrase,
        status=ExperimentStatus.ACTIVE,  # Auto-activate
        target_runs=target_runs,
        created_at=datetime.now()
    )
    
    db.add(experiment)
    db.commit()
    db.refresh(experiment)
    
    print(f"[EXPERIMENT] 🧪 Created experiment '{name}' (ID: {experiment.id})")
    print(f"[EXPERIMENT] 📝 Variant A: '{variant_a_phrase}'")
    print(f"[EXPERIMENT] 📝 Variant B: '{variant_b_phrase}'")
    print(f"[EXPERIMENT] 🎯 Target runs: {target_runs}")
    
    return experiment


def get_experiment_by_id(db: Session, experiment_id: int) -> Optional[Experiment]:
    """Get experiment by ID"""
    return db.query(Experiment).filter(Experiment.id == experiment_id).first()


def get_all_experiments(db: Session) -> list[Experiment]:
    """Get all experiments ordered by creation date"""
    return db.query(Experiment).order_by(Experiment.created_at.desc()).all()


def select_variant_for_affirmation(db: Session) -> Tuple[str, Optional[int], Optional[str]]:
    """Select variant for affirmation (A/B testing logic)
    
    50/50 random split between variants.
    Using random.choice() for simplicity - could use more sophisticated 
    randomization later if needed.
    """
    active_experiment = get_active_experiment(db)
    
    if not active_experiment:
        # No active experiment, use champion phrase (fallback behavior)
        champion_phrase = get_current_champion_phrase(db)
        return champion_phrase, None, None
    
    # Active experiment exists, randomly select variant
    # TODO: Could implement weighted randomization or other strategies
    variant = random.choice(['A', 'B'])
    phrase = active_experiment.variant_a_phrase if variant == 'A' else active_experiment.variant_b_phrase
    
    print(f"[EXPERIMENT] 🎲 Selected variant {variant} for experiment '{active_experiment.name}'")
    return phrase, active_experiment.id, variant


def check_and_complete_experiment(db: Session, experiment_id: int) -> None:
    """Check if experiment is complete and finalize if so"""
    experiment = get_experiment_by_id(db, experiment_id)
    if not experiment or experiment.status != ExperimentStatus.ACTIVE:
        return
    
    # Count completed affirmations for this experiment
    completed_count = db.query(AffirmationResult).filter(
        AffirmationResult.experiment_id == experiment_id,
        AffirmationResult.callback_received_at.isnot(None)
    ).count()
    
    print(f"[EXPERIMENT] 📊 Experiment '{experiment.name}' has {completed_count}/{experiment.target_runs} completed runs")
    
    if completed_count >= experiment.target_runs:
        print(f"[EXPERIMENT] 🏁 Experiment '{experiment.name}' completed! Analyzing results...")
        analyze_and_finalize_experiment(db, experiment)


def analyze_and_finalize_experiment(db: Session, experiment: Experiment) -> None:
    """Analyze experiment results and determine winner"""
    # Get results for each variant
    variant_a_results = db.query(AffirmationResult).filter(
        AffirmationResult.experiment_id == experiment.id,
        AffirmationResult.variant_used == 'A',
        AffirmationResult.callback_received_at.isnot(None)
    ).all()
    
    variant_b_results = db.query(AffirmationResult).filter(
        AffirmationResult.experiment_id == experiment.id,
        AffirmationResult.variant_used == 'B',
        AffirmationResult.callback_received_at.isnot(None)
    ).all()
    
    # Calculate win rates
    variant_a_wins = sum(1 for result in variant_a_results if result.joy_sparked)
    variant_b_wins = sum(1 for result in variant_b_results if result.joy_sparked)
    
    variant_a_rate = variant_a_wins / len(variant_a_results) if variant_a_results else 0.0
    variant_b_rate = variant_b_wins / len(variant_b_results) if variant_b_results else 0.0
    
    print(f"[EXPERIMENT] 📈 Variant A: {variant_a_wins}/{len(variant_a_results)} ({variant_a_rate:.2%})")
    print(f"[EXPERIMENT] 📈 Variant B: {variant_b_wins}/{len(variant_b_results)} ({variant_b_rate:.2%})")
    
    # Determine winner (tie goes to variant A to avoid unnecessary changes)
    # This is a business decision - when in doubt, stick with the current champion
    if variant_b_rate > variant_a_rate:
        winner_variant = 'B'
        winner_phrase = experiment.variant_b_phrase
        print(f"[EXPERIMENT] 🏆 Winner: Variant B ('{winner_phrase}')")
    else:
        winner_variant = 'A'
        winner_phrase = experiment.variant_a_phrase
        print(f"[EXPERIMENT] 🏆 Winner: Variant A ('{winner_phrase}')")
    
    # Update experiment
    experiment.status = ExperimentStatus.COMPLETED
    experiment.completed_at = datetime.now()
    experiment.winner_variant = winner_variant
    experiment.winner_phrase = winner_phrase
    
    # Update champion phrase if winner is not variant A
    if winner_variant == 'B':
        update_champion_phrase(db, winner_phrase)
    
    db.commit()
    print(f"[EXPERIMENT] ✅ Experiment '{experiment.name}' finalized!")


def update_champion_phrase(db: Session, new_phrase: str) -> None:
    """Update the champion phrase"""
    champion = db.query(ChampionPhrase).filter(ChampionPhrase.id == 1).first()
    if champion:
        champion.phrase = new_phrase
        champion.updated_at = datetime.now()
        db.commit()
        print(f"[CHAMPION] 🏆 Updated champion phrase to: '{new_phrase}'")


def compute_experiment_results(db: Session, experiment_id: int) -> dict:
    """Compute detailed results for an experiment"""
    experiment = get_experiment_by_id(db, experiment_id)
    if not experiment:
        raise ValueError(f"Experiment {experiment_id} not found")
    
    # Get all completed affirmations for this experiment
    completed_affirmations = db.query(AffirmationResult).filter(
        AffirmationResult.experiment_id == experiment_id,
        AffirmationResult.callback_received_at.isnot(None)
    ).all()
    
    # Separate by variant
    variant_a_results = [r for r in completed_affirmations if r.variant_used == 'A']
    variant_b_results = [r for r in completed_affirmations if r.variant_used == 'B']
    
    # Calculate metrics
    variant_a_wins = sum(1 for r in variant_a_results if r.joy_sparked)
    variant_b_wins = sum(1 for r in variant_b_results if r.joy_sparked)
    
    variant_a_rate = variant_a_wins / len(variant_a_results) if variant_a_results else 0.0
    variant_b_rate = variant_b_wins / len(variant_b_results) if variant_b_results else 0.0
    
    return {
        'experiment': experiment,
        'total_completed_runs': len(completed_affirmations),
        'variant_a': {
            'phrase': experiment.variant_a_phrase,
            'total_runs': len(variant_a_results),
            'successful_runs': variant_a_wins,
            'win_rate': variant_a_rate
        },
        'variant_b': {
            'phrase': experiment.variant_b_phrase,
            'total_runs': len(variant_b_results),
            'successful_runs': variant_b_wins,
            'win_rate': variant_b_rate
        },
        'winner_variant': experiment.winner_variant,
        'winner_phrase': experiment.winner_phrase,
        'is_complete': experiment.status == ExperimentStatus.COMPLETED
    }

