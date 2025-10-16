"""API route handlers"""
from fastapi import APIRouter, status, BackgroundTasks, Depends, HTTPException
from datetime import datetime
from sqlalchemy.orm import Session
import uuid

from app.schemas.models import (
    Message,
    AffirmationResponse,
    WebhookCallback,
    AffirmationHistoryItem,
    ChampionPhraseResponse,
    ExperimentCreate,
    ExperimentResponse,
    ExperimentSummary,
    ExperimentResults,
    VariantResults
)
from app.services.ferret_service import (
    process_affirmation_and_callback,
    create_affirmation_record,
    update_affirmation_result,
    select_variant_for_affirmation,
    create_experiment,
    get_experiment_by_id,
    get_all_experiments,
    compute_experiment_results
)
from app.db.session import get_db
from app.db.models import AffirmationResult, ChampionPhrase

router = APIRouter()


@router.get("/", response_model=Message)
async def root() -> Message:
    """Root endpoint returning a welcome message"""
    return Message(message="Welcome to Fickle Ferrets! 🦦 Share your words of affirmation and see if you can spark joy in our discerning ferrets. Visit /docs for interactive documentation.")


@router.get("/health")
async def health_check() -> dict[str, str]:
    """Health check endpoint"""
    return {"status": "healthy", "timestamp": datetime.now().isoformat()}


@router.post("/webhook/ferret-reaction")
async def webhook_ferret_reaction(callback: WebhookCallback) -> dict[str, str]:
    """Webhook endpoint to receive ferret joy reactions"""
    print(f"[WEBHOOK] 📬 Received ferret reaction for affirmation {callback.affirmation_id}")
    print(f"[WEBHOOK] 🦦 Ferret Response: {'✨ JOY SPARKED!' if callback.joy_sparked else '😑 Unimpressed.'}")
    print(f"[WEBHOOK] ⏰ Timestamp: {callback.timestamp}")
    
    # Update database with ferret reaction
    update_affirmation_result(callback.affirmation_id, callback.joy_sparked)
    
    return {"status": "received", "affirmation_id": callback.affirmation_id}


@router.post("/affirmation", response_model=AffirmationResponse, status_code=status.HTTP_202_ACCEPTED)
async def share_affirmation(
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
) -> AffirmationResponse:
    """Share affirmation with our fickle ferrets - supports A/B testing when experiment is active
    
    Modified this endpoint to support A/B testing. The core logic is now in the service layer
    to keep the endpoint clean and focused on HTTP concerns.
    """
    # Use A/B testing logic to select phrase and track experiment
    words_of_affirmation, experiment_id, variant_used = select_variant_for_affirmation(db)
    
    # Generate unique affirmation ID
    affirmation_id = str(uuid.uuid4())
    
    # Create database record for this affirmation (with experiment tracking)
    create_affirmation_record(affirmation_id, words_of_affirmation, experiment_id, variant_used)
    
    # Construct webhook URL (assuming localhost for development)
    webhook_url = "http://localhost:8000/webhook/ferret-reaction"
    
    # Add background task to share affirmation with ferrets and get their reaction
    background_tasks.add_task(
        process_affirmation_and_callback,
        affirmation_id,
        words_of_affirmation,
        webhook_url
    )
    
    print(f"[AFFIRMATION] 🦦 New affirmation received! ID: {affirmation_id}")
    print(f"[AFFIRMATION] 📝 Using phrase: '{words_of_affirmation}'")
    if experiment_id:
        print(f"[AFFIRMATION] 🧪 Experiment ID: {experiment_id}, Variant: {variant_used}")
    
    # Return immediately with affirmation ID
    return AffirmationResponse(
        affirmation_id=affirmation_id,
        message="Your words have been shared with the ferrets! They're contemplating... 🦦"
    )


@router.get("/champion", response_model=ChampionPhraseResponse)
async def get_champion_phrase(db: Session = Depends(get_db)) -> ChampionPhraseResponse:
    """Get the current champion phrase"""
    champion = db.query(ChampionPhrase).filter(ChampionPhrase.id == 1).first()
    return ChampionPhraseResponse(
        phrase=champion.phrase,
        updated_at=champion.updated_at
    )


@router.get("/affirmations/history", response_model=list[AffirmationHistoryItem])
async def get_affirmation_history(
    limit: int = 50,
    db: Session = Depends(get_db)
) -> list[AffirmationHistoryItem]:
    """Get history of affirmations and ferret reactions"""
    # Query database for recent affirmations
    results = db.query(AffirmationResult).order_by(
        AffirmationResult.created_at.desc()
    ).limit(limit).all()
    
    # Convert to response models
    return [
        AffirmationHistoryItem(
            affirmation_id=result.affirmation_id,
            words_of_affirmation=result.words_of_affirmation,
            joy_sparked=result.joy_sparked,
            created_at=result.created_at,
            callback_received_at=result.callback_received_at,
            experiment_id=result.experiment_id,
            variant_used=result.variant_used
        )
        for result in results
    ]


# Experiment management endpoints

@router.post("/experiments", response_model=ExperimentResponse, status_code=status.HTTP_201_CREATED)
async def create_experiment_endpoint(
    experiment_data: ExperimentCreate,
    db: Session = Depends(get_db)
) -> ExperimentResponse:
    """Create a new A/B testing experiment
    
    Returns 409 Conflict if there's already an active experiment.
    This enforces the business rule of one active experiment at a time.
    """
    try:
        experiment = create_experiment(
            db=db,
            name=experiment_data.name,
            variant_b_phrase=experiment_data.variant_b_phrase,
            target_runs=experiment_data.target_runs
        )
        return ExperimentResponse.from_orm(experiment)
    except ValueError as e:
        # Business rule violation - return appropriate HTTP status
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))


@router.get("/experiments", response_model=list[ExperimentSummary])
async def list_experiments(db: Session = Depends(get_db)) -> list[ExperimentSummary]:
    """List all experiments"""
    experiments = get_all_experiments(db)
    return [ExperimentSummary.from_orm(exp) for exp in experiments]


@router.get("/experiments/{experiment_id}", response_model=ExperimentResponse)
async def get_experiment(
    experiment_id: int,
    db: Session = Depends(get_db)
) -> ExperimentResponse:
    """Get experiment details by ID"""
    experiment = get_experiment_by_id(db, experiment_id)
    if not experiment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Experiment not found")
    return ExperimentResponse.from_orm(experiment)


@router.get("/experiments/{experiment_id}/results", response_model=ExperimentResults)
async def get_experiment_results(
    experiment_id: int,
    db: Session = Depends(get_db)
) -> ExperimentResults:
    """Get detailed results and analysis for an experiment"""
    try:
        results = compute_experiment_results(db, experiment_id)
        
        # Build VariantResults objects
        variant_a_results = VariantResults(
            variant="A",
            phrase=results['variant_a']['phrase'],
            total_runs=results['variant_a']['total_runs'],
            successful_runs=results['variant_a']['successful_runs'],
            win_rate=results['variant_a']['win_rate']
        )
        
        variant_b_results = VariantResults(
            variant="B",
            phrase=results['variant_b']['phrase'],
            total_runs=results['variant_b']['total_runs'],
            successful_runs=results['variant_b']['successful_runs'],
            win_rate=results['variant_b']['win_rate']
        )
        
        return ExperimentResults(
            experiment_id=experiment_id,
            experiment_name=results['experiment'].name,
            status=results['experiment'].status,
            target_runs=results['experiment'].target_runs,
            total_completed_runs=results['total_completed_runs'],
            variant_a_results=variant_a_results,
            variant_b_results=variant_b_results,
            winner_variant=results['winner_variant'],
            winner_phrase=results['winner_phrase'],
            is_complete=results['is_complete']
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

