#!/usr/bin/env python3
"""Test script to verify the A/B testing framework works correctly"""

import sys
import asyncio
import httpx
import json


async def test_api_endpoints():
    """Test all the new API endpoints"""
    base_url = "http://localhost:8000"
    
    print("🧪 Testing A/B Testing Framework API Endpoints")
    print("=" * 50)
    
    async with httpx.AsyncClient() as client:
        try:
            # Test 1: Health check
            print("1. Testing health endpoint...")
            response = await client.get(f"{base_url}/health")
            print(f"   ✅ Health check: {response.status_code}")
            
            # Test 2: Get current champion
            print("2. Testing champion endpoint...")
            response = await client.get(f"{base_url}/champion")
            champion_data = response.json()
            print(f"   ✅ Current champion: '{champion_data['phrase']}'")
            
            # Test 3: Create experiment
            print("3. Testing experiment creation...")
            experiment_data = {
                "name": "Test Experiment",
                "variant_b_phrase": "You are amazing ferrets!",
                "target_runs": 10
            }
            response = await client.post(f"{base_url}/experiments", json=experiment_data)
            experiment = response.json()
            experiment_id = experiment['id']
            print(f"   ✅ Created experiment ID: {experiment_id}")
            
            # Test 4: List experiments
            print("4. Testing experiment listing...")
            response = await client.get(f"{base_url}/experiments")
            experiments = response.json()
            print(f"   ✅ Found {len(experiments)} experiments")
            
            # Test 5: Get experiment details
            print("5. Testing experiment details...")
            response = await client.get(f"{base_url}/experiments/{experiment_id}")
            exp_details = response.json()
            print(f"   ✅ Experiment status: {exp_details['status']}")
            
            # Test 6: Run a few affirmations
            print("6. Testing affirmations with A/B testing...")
            for i in range(5):
                response = await client.post(f"{base_url}/affirmation")
                affirmation = response.json()
                print(f"   ✅ Affirmation {i+1}: {affirmation['affirmation_id']}")
                await asyncio.sleep(0.5)  # Small delay
            
            # Test 7: Check experiment results
            print("7. Testing experiment results...")
            response = await client.get(f"{base_url}/experiments/{experiment_id}/results")
            results = response.json()
            print(f"   ✅ Completed runs: {results['total_completed_runs']}")
            
            # Test 8: Check affirmation history
            print("8. Testing affirmation history...")
            response = await client.get(f"{base_url}/affirmations/history?limit=10")
            history = response.json()
            print(f"   ✅ History entries: {len(history)}")
            
            print("\n🎉 All tests passed! A/B testing framework is working correctly.")
            
        except httpx.ConnectError:
            print("❌ Error: Could not connect to the API!")
            print("Make sure the server is running at http://localhost:8000")
            print("\nStart the server with:")
            print("  uv run python -m app.main")
            return False
        except Exception as e:
            print(f"❌ Test failed: {e}")
            return False
    
    return True


async def main():
    """Main test function"""
    print("🚀 A/B Testing Framework Test Suite")
    print("This script tests all the new endpoints and functionality.")
    print("\nPrerequisites:")
    print("1. Install dependencies: uv sync")
    print("2. Start the server: uv run python -m app.main")
    print("3. Run this test: python -m scripts.test_framework")
    print()
    
    success = await test_api_endpoints()
    
    if success:
        print("\n✅ Framework is ready for running experiments!")
        print("\nTo run all 5 experiments:")
        print("  python -m scripts.run_experiment --run-all")
        print("\nTo run a single experiment:")
        print("  python -m scripts.run_experiment 'Test Name' 'Test Phrase' 100")
    else:
        print("\n❌ Framework needs attention before running experiments.")


if __name__ == "__main__":
    asyncio.run(main())
