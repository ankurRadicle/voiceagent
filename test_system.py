#!/usr/bin/env python3
"""
Test script for Voice Agent System
This script tests the basic functionality without making actual calls
"""

import asyncio
import sys
import json
from pathlib import Path

# Add app to Python path
sys.path.append(str(Path(__file__).parent))

from app.services.file_service import file_service
from app.services.audio_service import audio_service
from app.models.customer import Customer
from app.models.call_status import CallRecord, CallStatus
from datetime import datetime


async def test_file_service():
    """Test file service operations"""
    print("🧪 Testing File Service...")
    
    try:
        # Test reading customers
        customers = await file_service.read_customers()
        print(f"✅ Read {len(customers)} customers from file")
        
        if customers:
            customer = customers[0]
            print(f"✅ First customer: {customer.name} ({customer.phone_number})")
            
            # Test getting customer by ID
            found_customer = await file_service.get_customer_by_id(customer.id)
            if found_customer:
                print(f"✅ Successfully found customer by ID: {found_customer.id}")
            
            # Test getting pending customers
            pending = await file_service.get_pending_customers()
            print(f"✅ Found {len(pending)} pending customers")
            
            # Test getting high priority customers
            high_priority = await file_service.get_high_priority_customers()
            print(f"✅ Found {len(high_priority)} high priority customers")
        
        # Test call records
        call_records = await file_service.read_call_records()
        print(f"✅ Read {len(call_records)} call records from file")
        
        # Test statistics
        stats = await file_service.get_call_statistics()
        print(f"✅ Call statistics: {stats}")
        
        print("✅ File Service tests passed!\n")
        return True
        
    except Exception as e:
        print(f"❌ File Service test failed: {e}")
        return False


async def test_audio_service():
    """Test audio service operations"""
    print("🧪 Testing Audio Service...")
    
    try:
        # Test storage stats
        storage_stats = audio_service.get_storage_stats()
        print(f"✅ Storage stats: {storage_stats}")
        
        # Test listing recordings
        recordings = await audio_service.list_recordings()
        print(f"✅ Found {recordings['count']} recordings")
        
        # Test filename generation
        filename = audio_service.generate_filename("test_customer", 0, "test_sid")
        print(f"✅ Generated filename: {filename}")
        
        print("✅ Audio Service tests passed!\n")
        return True
        
    except Exception as e:
        print(f"❌ Audio Service test failed: {e}")
        return False


async def test_data_models():
    """Test data model validation"""
    print("🧪 Testing Data Models...")
    
    try:
        # Test Customer model
        customer_data = {
            "id": "test_001",
            "name": "Test User",
            "phone_number": "5551234567",  # Will be formatted to +15551234567
            "email": "test@example.com",
            "questions": ["How are you?", "What's your favorite color?"],
            "created_at": datetime.now()
        }
        
        customer = Customer(**customer_data)
        print(f"✅ Customer model created: {customer.name}")
        print(f"✅ Phone number formatted: {customer.phone_number}")
        print(f"✅ Can attempt call: {customer.can_attempt_call()}")
        
        # Test CallRecord model
        call_record = CallRecord(
            customer_id="test_001",
            customer_name="Test User",
            phone_number="+15551234567",
            call_status=CallStatus.INITIATED,
            total_questions=2,
            started_at=datetime.now()
        )
        print(f"✅ Call record created: {call_record.call_status}")
        print(f"✅ Is successful: {call_record.is_successful}")
        print(f"✅ Completion rate: {call_record.completion_rate}%")
        
        print("✅ Data Model tests passed!\n")
        return True
        
    except Exception as e:
        print(f"❌ Data Model test failed: {e}")
        return False


async def test_system_integration():
    """Test basic system integration"""
    print("🧪 Testing System Integration...")
    
    try:
        # Test creating a backup
        backup_success = await file_service.backup_files()
        print(f"✅ Backup creation: {'Success' if backup_success else 'Failed'}")
        
        # Test directory structure
        from app.config.settings import settings
        customers_file = Path(settings.customers_file)
        recordings_dir = Path(settings.recordings_dir)
        
        print(f"✅ Customers file exists: {customers_file.exists()}")
        print(f"✅ Recordings directory exists: {recordings_dir.exists()}")
        
        print("✅ System Integration tests passed!\n")
        return True
        
    except Exception as e:
        print(f"❌ System Integration test failed: {e}")
        return False


def test_api_structure():
    """Test API endpoint structure (import test)"""
    print("🧪 Testing API Structure...")
    
    try:
        from app.api.routes import router as api_router
        from app.api.webhooks import router as webhook_router
        from app.main import app
        
        print("✅ API routes imported successfully")
        print("✅ Webhook routes imported successfully")
        print("✅ Main FastAPI app imported successfully")
        
        print("✅ API Structure tests passed!\n")
        return True
        
    except Exception as e:
        print(f"❌ API Structure test failed: {e}")
        return False


async def run_all_tests():
    """Run all system tests"""
    print("🚀 Starting Voice Agent System Tests...\n")
    
    tests = [
        ("Data Models", test_data_models()),
        ("File Service", test_file_service()),
        ("Audio Service", test_audio_service()),
        ("API Structure", test_api_structure()),
        ("System Integration", test_system_integration())
    ]
    
    passed = 0
    failed = 0
    
    for test_name, test_coro in tests:
        if asyncio.iscoroutine(test_coro):
            result = await test_coro
        else:
            result = test_coro
            
        if result:
            passed += 1
        else:
            failed += 1
    
    print(f"📊 Test Results:")
    print(f"✅ Passed: {passed}")
    print(f"❌ Failed: {failed}")
    print(f"📈 Success Rate: {(passed / (passed + failed)) * 100:.1f}%")
    
    if failed == 0:
        print("\n🎉 All tests passed! System is ready for Phase 2.")
    else:
        print(f"\n⚠️  {failed} test(s) failed. Please check the issues above.")
    
    return failed == 0


if __name__ == "__main__":
    success = asyncio.run(run_all_tests())
    sys.exit(0 if success else 1)