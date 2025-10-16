# Fickle Ferrets API 🦦

Share words of affirmation with fickle ferrets and see if you spark joy! A FastAPI demo showing async webhook patterns with background processing, SQLite persistence, and **A/B testing capabilities**.

## 🚀 Quick Start

```bash
# Install dependencies (requires uv: https://docs.astral.sh/uv/)
uv sync

# Start the server (database auto-creates on first run)
uv run python -m app.main

# View current champion phrase
curl http://localhost:8000/champion

# Send an affirmation (uses champion phrase automatically)
curl -X POST http://localhost:8000/affirmation

# Run A/B testing experiments
uv run python -m scripts.run_experiment --run-all

# View history in browser
open http://localhost:8000/affirmations/history
```

**API Docs**: http://localhost:8000/docs

## What it is

Fickle Ferrets is the hottest app that sends affirmations to our talented, but fickle ferrets, and gets a response back as to whether these words sparked joy in the ferrets or not. The app uses a "champion phrase" system - there's always a current champion affirmation stored in the database that gets sent to the ferrets.

**New Feature**: The app now includes a complete A/B testing framework that allows you to systematically test new affirmation phrases against the current champion to find phrases that spark more joy in our ferrets!

## 📋 How It Works

### Basic Flow
1. **POST /affirmation** → Sends champion phrase to ferrets, returns immediately with affirmation ID (202 Accepted)
2. **Background**: Shares the champion phrase with ferrets via external API, waits 0-1 seconds
3. **Webhook callback**: Ferrets' reaction posted to `/webhook/ferret-reaction`
4. **Database**: Everything logged to `fickle_ferrets.db` (SQLite), including the champion phrase
5. **GET /affirmations/history** → View all past affirmations and reactions
6. **GET /champion** → View the current champion phrase

### A/B Testing Flow
1. **Create Experiment** → POST `/experiments` with new phrase to test
2. **Random Selection** → `/affirmation` randomly picks variant A (champion) or B (new phrase)
3. **Track Results** → Each affirmation is tagged with experiment ID and variant used
4. **Auto-Completion** → When target runs reached, system calculates win rates
5. **Champion Update** → Winning phrase becomes new champion automatically

**Flow Diagram:**
```
POST /affirmation → Create DB record → Return 202 Accepted
    ↓ (background)
Call external API → Wait 0-1s → POST to webhook → Update DB
```

## 🔌 Key Endpoints

### Basic Endpoints
| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/affirmation` | Send affirmation to ferrets (supports A/B testing when experiment active) |
| `GET` | `/champion` | **View current champion phrase** |
| `GET` | `/affirmations/history?limit=50` | View all stored affirmations & results (includes experiment data) |
| `GET` | `/health` | Health check |
| `GET` | `/` | Welcome message |

### A/B Testing Endpoints
| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/experiments` | Create new A/B test experiment |
| `GET` | `/experiments` | List all experiments |
| `GET` | `/experiments/{id}` | Get experiment details |
| `GET` | `/experiments/{id}/results` | Get detailed experiment results and analysis |

### Example: View Champion Phrase

```bash
curl http://localhost:8000/champion
```

**Response:**
```json
{
  "phrase": "Whoosa good ferret!",
  "updated_at": "2025-10-11T12:00:00.000"
}
```

### Example: Send Affirmation

```bash
curl -X POST http://localhost:8000/affirmation
```

**Response:**
```json
{
  "affirmation_id": "a1b2c3d4-...",
  "message": "Your words have been shared with the ferrets! They're contemplating... 🦦"
}
```

*Note: The affirmation endpoint automatically uses the current champion phrase from the database - no request body needed!*

### Example: Create A/B Test Experiment

```bash
curl -X POST http://localhost:8000/experiments \
  -H "Content-Type: application/json" \
  -d '{"name": "Test New Phrase", "variant_b_phrase": "You are amazing!", "target_runs": 100}'
```

**Response:**
```json
{
  "id": 1,
  "name": "Test New Phrase",
  "variant_a_phrase": "Whoosa good ferret!",
  "variant_b_phrase": "You are amazing!",
  "status": "active",
  "target_runs": 100,
  "created_at": "2025-10-16T14:45:11.957423"
}
```

### Example: Get Experiment Results

```bash
curl http://localhost:8000/experiments/1/results
```

**Response:**
```json
{
  "experiment_id": 1,
  "experiment_name": "Test New Phrase",
  "status": "completed",
  "total_completed_runs": 100,
  "variant_a_results": {
    "variant": "A",
    "phrase": "Whoosa good ferret!",
    "total_runs": 50,
    "successful_runs": 30,
    "win_rate": 0.6
  },
  "variant_b_results": {
    "variant": "B", 
    "phrase": "You are amazing!",
    "total_runs": 50,
    "successful_runs": 35,
    "win_rate": 0.7
  },
  "winner_variant": "B",
  "winner_phrase": "You are amazing!",
  "is_complete": true
}
```

### Example: View History

```bash
curl http://localhost:8000/affirmations/history
```

**Response:**
```json
[
  {
    "affirmation_id": "a1b2c3d4-...",
    "words_of_affirmation": "You are amazing!",
    "joy_sparked": true,
    "created_at": "2025-10-11T12:34:56.789",
    "callback_received_at": "2025-10-11T12:35:01.234"
  }
]
```

## 🧪 Running A/B Tests

### Using the Script (Recommended)

The easiest way to run experiments is using the provided script:

```bash
# Run all 5 predefined experiments
uv run python -m scripts.run_experiment --run-all

# Run a single experiment
uv run python -m scripts.run_experiment "My Test" "You are awesome!" 100

# Test the framework
uv run python -m scripts.test_framework
```

### Manual API Usage

You can also create and run experiments manually:

```bash
# 1. Create experiment
curl -X POST http://localhost:8000/experiments \
  -H "Content-Type: application/json" \
  -d '{"name": "Manual Test", "variant_b_phrase": "Ferrets are the best!", "target_runs": 50}'

# 2. Send affirmations (will randomly pick variant A or B)
for i in {1..50}; do curl -X POST http://localhost:8000/affirmation; sleep 0.1; done

# 3. Check results
curl http://localhost:8000/experiments/1/results
```

### Business Rules

- **One Active Experiment**: Only one experiment can be active at a time
- **Auto-Activation**: New experiments automatically activate if none are running
- **50/50 Split**: Affirmations are randomly split between variants A and B
- **Auto-Completion**: Experiments complete automatically when target runs are reached
- **Champion Updates**: Winning phrases automatically become the new champion
- **Tie-Breaking**: If win rates are equal, variant A (current champion) wins

## 🗄️ Database

**SQLite database** (`fickle_ferrets.db`) auto-creates on startup and stores:
- Current champion phrase (seeds with default on first run)
- All affirmations sent (with experiment tracking)
- Ferret reactions (joy sparked or not)
- Experiment metadata and results
- Timestamps for creation and callback

**View data:** Use the `/affirmations/history` or `/champion` endpoints (see above)

**Reset database:**
```bash
rm fickle_ferrets.db  # Will recreate on next startup with default champion phrase
```

## 📁 Project Structure

```
app/
├── main.py              # FastAPI app + DB initialization
├── api/routes.py        # All endpoints (including A/B testing)
├── schemas/models.py    # Pydantic models (including experiment schemas)
├── services/ferret_service.py  # Business logic + DB operations + A/B testing
└── db/
    ├── base.py          # SQLAlchemy base
    ├── models.py        # DB models (including Experiment model)
    └── session.py       # DB session

scripts/
├── post_affirm.py       # CLI tool for single affirmations
├── run_experiment.py    # CLI tool for running A/B tests
└── test_framework.py    # Test script to verify A/B testing functionality
```

## 🎨 Features

### Core Features
- ✅ **Async webhook pattern** with FastAPI BackgroundTasks
- ✅ **SQLite persistence** with SQLAlchemy 2.0
- ✅ **CLI tool** (`post_affirm` command)
- ✅ **Modular architecture** (api, schemas, services, db)
- ✅ **Type hints** throughout (Python 3.13+)
- ✅ **Interactive API docs** (Swagger UI)

### A/B Testing Features
- ✅ **Complete A/B testing framework** with experiment management
- ✅ **Random variant selection** (50/50 split)
- ✅ **Automatic experiment completion** and winner determination
- ✅ **Champion phrase updates** based on experiment results
- ✅ **Experiment tracking** in affirmation history
- ✅ **Batch experiment execution** via CLI scripts
- ✅ **Comprehensive results analysis** with win rates and statistics

## 🛠️ Development

**Install uv** (if needed):
```bash
# Windows
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"

# macOS/Linux
curl -LsSf https://astral.sh/uv/install.sh | sh
```

**Run server with auto-reload:**
```bash
uv run python -m app.main
```

**View logs in console:**
```
[DATABASE] 🗄️  Initializing SQLite database...
[DATABASE] 🏆 Champion phrase loaded: 'Whoosa good ferret!'
[AFFIRMATION] 🦦 New affirmation received! ID: a1b2c3d4-...
[AFFIRMATION] 📝 Using champion phrase: 'Whoosa good ferret!'
[FERRETS] 🤔 Ferrets are contemplating... (0.78 seconds)
[WEBHOOK] 🦦 Ferret Response: ✨ JOY SPARKED!
[DATABASE] 💾 Updated affirmation result: a1b2c3d4-... (joy=True)
```

## 📝 Notes

- Created for interview case study demonstrating FastAPI best practices
- Integrates with external Spark Joy API: `https://spark-joy.local-services.workers.dev/spark`
- All data persisted locally in SQLite (portable, can backup)
- Database file gitignored

---

**Why Fickle Ferrets?** Because simulating a real transaction was boring. 🦦
