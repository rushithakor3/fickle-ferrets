#!/usr/bin/env python3
"""CLI tool to run A/B testing experiments with the Fickle Ferrets API."""

import sys
import asyncio
import httpx
import json
import time
from typing import NoReturn, Optional


async def check_active_experiment() -> Optional[dict]:
    """Check if there's an active experiment and return its details"""
    api_url = "http://localhost:8000/experiments"
    
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(api_url, timeout=10.0)
            response.raise_for_status()
            
            experiments = response.json()
            for exp in experiments:
                if exp.get("status") == "active":
                    return exp
            return None
            
    except Exception as e:
        print(f"❌ Error checking active experiments: {e}")
        return None


async def create_experiment(name: str, variant_b_phrase: str, target_runs: int = 100) -> Optional[int]:
    """Create a new experiment and return its ID"""
    api_url = "http://localhost:8000/experiments"
    
    payload = {
        "name": name,
        "variant_b_phrase": variant_b_phrase,
        "target_runs": target_runs
    }
    
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(api_url, json=payload, timeout=10.0)
            response.raise_for_status()
            
            data = response.json()
            experiment_id = data.get("id")
            print(f"✅ Created experiment '{name}' (ID: {experiment_id})")
            print(f"📝 Variant A: '{data.get('variant_a_phrase')}'")
            print(f"📝 Variant B: '{data.get('variant_b_phrase')}'")
            print(f"🎯 Target runs: {target_runs}")
            return experiment_id
            
    except httpx.ConnectError:
        print("❌ Error: Could not connect to the API!")
        print("Make sure the server is running at http://localhost:8000")
        return None
    except httpx.HTTPStatusError as e:
        print(f"❌ HTTP Error: {e.response.status_code}")
        print(f"Response: {e.response.text}")
        return None
    except Exception as e:
        print(f"❌ Error creating experiment: {e}")
        return None


async def run_affirmations(count: int) -> None:
    """Run N affirmations by calling the /affirmation endpoint
    
    Added small delay between requests to be nice to the server.
    Could parallelize this later if we need faster execution.
    """
    api_url = "http://localhost:8000/affirmation"
    
    print(f"🚀 Running {count} affirmations...")
    
    async with httpx.AsyncClient() as client:
        for i in range(count):
            try:
                response = await client.post(api_url, timeout=10.0)
                response.raise_for_status()
                
                data = response.json()
                affirmation_id = data.get("affirmation_id", "unknown")
                
                if (i + 1) % 20 == 0:  # Progress update every 20 requests - good balance of info vs noise
                    print(f"📊 Progress: {i + 1}/{count} affirmations sent")
                
                # Small delay to avoid overwhelming the server
                # 0.1s seems reasonable for this use case
                await asyncio.sleep(0.1)
                
            except Exception as e:
                print(f"❌ Error sending affirmation {i + 1}: {e}")
                continue  # Keep going even if some fail
    
    print(f"✅ Completed sending {count} affirmations!")


async def wait_for_experiment_completion(experiment_id: int, target_runs: int) -> None:
    """Wait for experiment to complete by checking results periodically"""
    api_url = f"http://localhost:8000/experiments/{experiment_id}/results"
    
    print(f"⏳ Waiting for experiment {experiment_id} to complete...")
    print(f"🎯 Target: {target_runs} completed runs")
    
    while True:
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(api_url, timeout=10.0)
                response.raise_for_status()
                
                data = response.json()
                completed_runs = data.get("total_completed_runs", 0)
                is_complete = data.get("is_complete", False)
                
                print(f"📊 Completed runs: {completed_runs}/{target_runs}")
                
                if is_complete:
                    print("🎉 Experiment completed!")
                    return
                
                # Wait 5 seconds before checking again
                await asyncio.sleep(5)
                
        except Exception as e:
            print(f"❌ Error checking experiment status: {e}")
            await asyncio.sleep(5)


async def get_experiment_results(experiment_id: int) -> None:
    """Get and display experiment results"""
    api_url = f"http://localhost:8000/experiments/{experiment_id}/results"
    
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(api_url, timeout=10.0)
            response.raise_for_status()
            
            data = response.json()
            
            print("\n" + "="*60)
            print(f"📊 EXPERIMENT RESULTS: {data.get('experiment_name')}")
            print("="*60)
            
            variant_a = data.get("variant_a_results", {})
            variant_b = data.get("variant_b_results", {})
            
            print(f"📝 Variant A: '{variant_a.get('phrase')}'")
            print(f"   Runs: {variant_a.get('total_runs')}, Wins: {variant_a.get('successful_runs')}, Rate: {variant_a.get('win_rate', 0):.2%}")
            
            print(f"📝 Variant B: '{variant_b.get('phrase')}'")
            print(f"   Runs: {variant_b.get('total_runs')}, Wins: {variant_b.get('successful_runs')}, Rate: {variant_b.get('win_rate', 0):.2%}")
            
            winner_variant = data.get("winner_variant")
            winner_phrase = data.get("winner_phrase")
            
            if winner_variant:
                print(f"\n🏆 WINNER: Variant {winner_variant}")
                print(f"🏆 WINNING PHRASE: '{winner_phrase}'")
            else:
                print("\n⏳ Experiment still in progress...")
            
            print("="*60)
            
    except Exception as e:
        print(f"❌ Error getting results: {e}")


async def run_single_experiment(name: str, variant_b_phrase: str, target_runs: int = 100) -> None:
    """Run a complete experiment: create, execute, wait, and show results"""
    print(f"\n🧪 Starting experiment: '{name}'")
    print(f"📝 Testing phrase: '{variant_b_phrase}'")
    
    # Check for active experiments first - this handles the case where we're resuming
    # or if there's already an experiment running from a previous session
    active_exp = await check_active_experiment()
    if active_exp:
        print(f"⚠️  Found active experiment: '{active_exp['name']}' (ID: {active_exp['id']})")
        print("🔄 Using existing active experiment instead of creating new one...")
        experiment_id = active_exp['id']
    else:
        # Create experiment - this will auto-activate if no active experiment exists
        experiment_id = await create_experiment(name, variant_b_phrase, target_runs)
        if not experiment_id:
            return
    
    # Run affirmations
    await run_affirmations(target_runs)
    
    # Wait for completion
    await wait_for_experiment_completion(experiment_id, target_runs)
    
    # Show results
    await get_experiment_results(experiment_id)


async def main() -> None:
    """Main function to run A/B testing experiments"""
    if len(sys.argv) < 2:
        print("❌ Error: Please provide experiment details!")
        print("\nUsage:")
        print('  uv run python -m scripts.run_experiment "Experiment Name" "Variant B Phrase" [target_runs]')
        print('  python -m scripts.run_experiment "Test 1" "You are amazing!" 100')
        print("\nOr run all 5 experiments:")
        print('  python -m scripts.run_experiment --run-all')
        sys.exit(1)
    
    # Check if running all experiments
    if sys.argv[1] == "--run-all":
        print("🚀 Running all 5 A/B testing experiments...")
        
        experiments = [
            ("Experiment 1", "You are the best ferret ever!"),
            ("Experiment 2", "Ferrets rule the world!"),
            ("Experiment 3", "Cute ferret vibes!"),
            ("Experiment 4", "Amazing ferret energy!"),
            ("Experiment 5", "Super ferret powers!")
        ]
        
        for i, (name, phrase) in enumerate(experiments, 1):
            print(f"\n{'='*80}")
            print(f"🧪 RUNNING EXPERIMENT {i}/5")
            print(f"{'='*80}")
            
            try:
                await run_single_experiment(name, phrase, 100)
                print(f"✅ Experiment {i} completed successfully!")
            except Exception as e:
                print(f"❌ Experiment {i} failed: {e}")
                print("🔄 Continuing with next experiment...")
            
            if i < 5:  # Don't wait after the last experiment
                print(f"\n⏳ Waiting 5 seconds before next experiment...")
                await asyncio.sleep(5)
        
        print(f"\n🎉 All 5 experiments completed!")
        print("📊 Check the server logs and database for detailed results.")
        return
    
    # Single experiment mode
    name = sys.argv[1]
    variant_b_phrase = sys.argv[2] if len(sys.argv) > 2 else "You are amazing!"
    target_runs = int(sys.argv[3]) if len(sys.argv) > 3 else 100
    
    try:
        await run_single_experiment(name, variant_b_phrase, target_runs)
    except Exception as e:
        print(f"❌ Experiment failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
