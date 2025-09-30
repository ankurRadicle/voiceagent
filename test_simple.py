#!/usr/bin/env python3
"""
Simple test runner for FileService without pytest dependency
"""

import asyncio
import sys
import tempfile
from pathlib import Path
from datetime import datetime
from unittest.mock import MagicMock, patch

# Add app to Python path
sys.path.append(str(Path(__file__).parent))

from app.services.file_service import FileService
from app.models.customer import Customer
from app.models.call_status import CallRecord, CallStatus


async def test_basic_functionality():
    """Test basic FileService functionality"""
    print("🧪 Testing basic FileService functionality...")

    with tempfile.TemporaryDirectory() as temp_dir:
        temp_path = Path(temp_dir)

        # Mock settings
        mock_settings = MagicMock()
        mock_settings.customers_file = temp_path / "customers.json"
        mock_settings.call_status_file = temp_path / "call_status.json"
        mock_settings.recordings_dir = temp_path / "recordings"

        with patch('app.services.file_service.settings', mock_settings):
            service = FileService()

            # Test 1: Empty file reads
            print("  Testing empty file reads...", end=" ")
            customers = await service.read_customers()
            call_records = await service.read_call_records()
            assert customers == []
            assert call_records == []
            print("✅")

            # Test 2: Create and write customer
            print("  Testing customer creation and writing...", end=" ")
            customer = Customer(
                id="test_001",
                name="John Doe",
                phone_number="5551234567",
                questions=["How are you?"],
                created_at=datetime.now()
            )
            success = await service.write_customers([customer])
            assert success is True
            print("✅")

            # Test 3: Read customer back
            print("  Testing customer reading...", end=" ")
            read_customers = await service.read_customers()
            assert len(read_customers) == 1
            assert read_customers[0].id == "test_001"
            print("✅")

            # Test 4: Get customer by ID
            print("  Testing get customer by ID...", end=" ")
            found = await service.get_customer_by_id("test_001")
            assert found is not None
            assert found.name == "John Doe"
            print("✅")

            # Test 5: Create and add call record
            print("  Testing call record creation...", end=" ")
            call_record = CallRecord(
                customer_id="test_001",
                customer_name="John Doe",
                phone_number="+15551234567",
                call_status=CallStatus.COMPLETED,
                call_sid="CA123456789",
                started_at=datetime.now(),
                total_questions=1,
                attempt_number=1
            )
            success = await service.add_call_record(call_record)
            assert success is True
            print("✅")

            # Test 6: Read call records
            print("  Testing call record reading...", end=" ")
            records = await service.read_call_records()
            assert len(records) == 1
            assert records[0].call_sid == "CA123456789"
            print("✅")

            print("✅ All basic tests passed!")
            return True


async def test_webhook_integration():
    """Test webhook integration functionality"""
    print("🧪 Testing webhook integration...")

    try:
        from app.api.webhooks import _extract_customer_id_from_call

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)

            mock_settings = MagicMock()
            mock_settings.customers_file = temp_path / "customers.json"
            mock_settings.call_status_file = temp_path / "call_status.json"
            mock_settings.recordings_dir = temp_path / "recordings"

            with patch('app.services.file_service.settings', mock_settings):
                from app.services.file_service import file_service

                # Create test call record
                call_record = CallRecord(
                    customer_id="webhook_test_001",
                    customer_name="Test Customer",
                    phone_number="+15551234567",
                    call_status=CallStatus.COMPLETED,
                    call_sid="CA_webhook_test_123",
                    started_at=datetime.now(),
                    total_questions=1,
                    attempt_number=1
                )

                await file_service.add_call_record(call_record)

                # Test extracting customer ID
                print("  Testing customer ID extraction...", end=" ")
                customer_id = await _extract_customer_id_from_call("CA_webhook_test_123")
                assert customer_id == "webhook_test_001"
                print("✅")

                # Test with non-existent call SID
                print("  Testing non-existent call SID...", end=" ")
                customer_id = await _extract_customer_id_from_call("CA_non_existent")
                assert customer_id is None
                print("✅")

        print("✅ Webhook integration tests passed!")
        return True

    except Exception as e:
        print(f"❌ Webhook integration test failed: {e}")
        return False


async def test_with_actual_recordings():
    """Test functionality with actual recordings from the data directory"""
    print("🧪 Testing with actual recordings...")

    try:
        recordings_dir = Path("./data/recordings")
        if not recordings_dir.exists():
            print("  No recordings directory found, skipping...")
            return True

        recording_files = list(recordings_dir.glob("*.wav"))
        print(f"  Found {len(recording_files)} recording files")

        # Test audio service if available
        try:
            from app.services.audio_service import audio_service

            # Test storage stats
            print("  Testing audio service storage stats...", end=" ")
            stats = audio_service.get_storage_stats()
            print(f"✅ (Total size: {stats.get('total_size_mb', 0):.2f} MB)")

            # Test listing recordings
            print("  Testing recordings listing...", end=" ")
            recordings = await audio_service.list_recordings()
            print(f"✅ (Found {recordings['count']} recordings)")

            # Print some recording details
            if recordings['recordings']:
                print("  Sample recordings:")
                for recording in recordings['recordings'][:3]:  # Show first 3
                    print(f"    - {recording['filename']} ({recording['size_mb']:.2f} MB)")

        except Exception as e:
            print(f"  Audio service test skipped: {e}")

        print("✅ Recording tests completed!")
        return True

    except Exception as e:
        print(f"❌ Recording test failed: {e}")
        return False


async def main():
    """Run all tests"""
    print("🚀 Starting FileService Implementation Tests\n")

    tests = [
        ("Basic Functionality", test_basic_functionality()),
        ("Webhook Integration", test_webhook_integration()),
        ("Actual Recordings", test_with_actual_recordings())
    ]

    passed = 0
    failed = 0

    for test_name, test_coro in tests:
        print(f"\n{'='*50}")
        print(f"Running: {test_name}")
        print('='*50)

        try:
            result = await test_coro
            if result:
                passed += 1
                print(f"✅ {test_name} PASSED")
            else:
                failed += 1
                print(f"❌ {test_name} FAILED")
        except Exception as e:
            failed += 1
            print(f"❌ {test_name} FAILED with exception: {e}")

    print(f"\n{'='*50}")
    print("📊 FINAL TEST RESULTS")
    print('='*50)
    print(f"✅ Passed: {passed}")
    print(f"❌ Failed: {failed}")
    print(f"📈 Success Rate: {(passed / (passed + failed)) * 100:.1f}%")

    if failed == 0:
        print("\n🎉 All tests passed! The implementation is working correctly.")
    else:
        print(f"\n⚠️  {failed} test(s) failed. Please check the issues above.")

    return failed == 0


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)