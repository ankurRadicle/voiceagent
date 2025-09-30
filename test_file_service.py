#!/usr/bin/env python3
"""
Comprehensive unit tests for FileService
"""

import asyncio
import pytest
import json
import tempfile
import shutil
from pathlib import Path
from datetime import datetime
from unittest.mock import AsyncMock, patch, MagicMock

# Add app to Python path
import sys
sys.path.append(str(Path(__file__).parent))

from app.services.file_service import FileService
from app.models.customer import Customer
from app.models.call_status import CallRecord, CallStatus


class TestFileService:
    """Test class for FileService functionality"""

    @pytest.fixture
    async def temp_file_service(self):
        """Create a temporary FileService instance for testing"""
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)

            # Create a mock settings object
            mock_settings = MagicMock()
            mock_settings.customers_file = temp_path / "customers.json"
            mock_settings.call_status_file = temp_path / "call_status.json"
            mock_settings.recordings_dir = temp_path / "recordings"

            with patch('app.services.file_service.settings', mock_settings):
                service = FileService()
                yield service

    @pytest.fixture
    def sample_customer(self):
        """Create a sample customer for testing"""
        return Customer(
            id="test_001",
            name="John Doe",
            phone_number="5551234567",
            email="john@example.com",
            questions=["How are you?", "What's your favorite color?"],
            priority=1,
            created_at=datetime.now(),
            attempts=0,
            max_attempts=3
        )

    @pytest.fixture
    def sample_call_record(self):
        """Create a sample call record for testing"""
        return CallRecord(
            customer_id="test_001",
            customer_name="John Doe",
            phone_number="+15551234567",
            call_status=CallStatus.COMPLETED,
            call_duration=120,
            responses_recorded=2,
            total_questions=2,
            call_sid="CA123456789",
            started_at=datetime.now(),
            completed_at=datetime.now(),
            attempt_number=1
        )

    async def test_read_customers_empty_file(self, temp_file_service):
        """Test reading customers from empty/non-existent file"""
        customers = await temp_file_service.read_customers()
        assert customers == []

    async def test_write_and_read_customers(self, temp_file_service, sample_customer):
        """Test writing and reading customers"""
        # Write customers
        customers = [sample_customer]
        success = await temp_file_service.write_customers(customers)
        assert success is True

        # Read customers back
        read_customers = await temp_file_service.read_customers()
        assert len(read_customers) == 1
        assert read_customers[0].id == sample_customer.id
        assert read_customers[0].name == sample_customer.name
        assert read_customers[0].phone_number == sample_customer.phone_number

    async def test_get_customer_by_id(self, temp_file_service, sample_customer):
        """Test getting customer by ID"""
        # Write customer first
        await temp_file_service.write_customers([sample_customer])

        # Get customer by ID
        found_customer = await temp_file_service.get_customer_by_id("test_001")
        assert found_customer is not None
        assert found_customer.id == "test_001"

        # Test non-existent customer
        not_found = await temp_file_service.get_customer_by_id("non_existent")
        assert not_found is None

    async def test_remove_customer(self, temp_file_service, sample_customer):
        """Test removing a customer"""
        # Create multiple customers
        customer2 = Customer(
            id="test_002",
            name="Jane Doe",
            phone_number="5551234568",
            questions=["Hello"],
            created_at=datetime.now()
        )
        await temp_file_service.write_customers([sample_customer, customer2])

        # Remove one customer
        success = await temp_file_service.remove_customer("test_001")
        assert success is True

        # Verify customer was removed
        customers = await temp_file_service.read_customers()
        assert len(customers) == 1
        assert customers[0].id == "test_002"

        # Test removing non-existent customer
        success = await temp_file_service.remove_customer("non_existent")
        assert success is False

    async def test_update_customer_attempts(self, temp_file_service, sample_customer):
        """Test updating customer attempt count"""
        await temp_file_service.write_customers([sample_customer])

        # Update attempts
        success = await temp_file_service.update_customer_attempts("test_001")
        assert success is True

        # Verify attempt count increased
        customer = await temp_file_service.get_customer_by_id("test_001")
        assert customer.attempts == 1

        # Test updating non-existent customer
        success = await temp_file_service.update_customer_attempts("non_existent")
        assert success is False

    async def test_read_call_records_empty(self, temp_file_service):
        """Test reading call records from empty file"""
        records = await temp_file_service.read_call_records()
        assert records == []

    async def test_write_and_read_call_records(self, temp_file_service, sample_call_record):
        """Test writing and reading call records"""
        # Write call records
        records = [sample_call_record]
        success = await temp_file_service.write_call_records(records)
        assert success is True

        # Read call records back
        read_records = await temp_file_service.read_call_records()
        assert len(read_records) == 1
        assert read_records[0].customer_id == sample_call_record.customer_id
        assert read_records[0].call_sid == sample_call_record.call_sid
        assert read_records[0].call_status == sample_call_record.call_status

    async def test_add_call_record(self, temp_file_service, sample_call_record):
        """Test adding a call record"""
        success = await temp_file_service.add_call_record(sample_call_record)
        assert success is True

        # Verify record was added
        records = await temp_file_service.read_call_records()
        assert len(records) == 1
        assert records[0].call_sid == sample_call_record.call_sid

    async def test_update_call_record(self, temp_file_service, sample_call_record):
        """Test updating a call record"""
        # Add initial record
        await temp_file_service.add_call_record(sample_call_record)

        # Update record
        updates = {
            "call_status": CallStatus.FAILED,
            "error_message": "Test error"
        }
        success = await temp_file_service.update_call_record(
            "test_001", "CA123456789", updates
        )
        assert success is True

        # Verify update
        records = await temp_file_service.read_call_records()
        assert records[0].call_status == CallStatus.FAILED
        assert records[0].error_message == "Test error"

        # Test updating non-existent record
        success = await temp_file_service.update_call_record(
            "non_existent", "CA000000000", updates
        )
        assert success is False

    async def test_get_pending_customers(self, temp_file_service):
        """Test getting pending customers"""
        # Create customers with different attempt counts
        customer1 = Customer(
            id="test_001",
            name="Pending Customer",
            phone_number="5551234567",
            questions=["Hello"],
            created_at=datetime.now(),
            attempts=0,
            max_attempts=3
        )
        customer2 = Customer(
            id="test_002",
            name="Exhausted Customer",
            phone_number="5551234568",
            questions=["Hello"],
            created_at=datetime.now(),
            attempts=3,
            max_attempts=3
        )

        await temp_file_service.write_customers([customer1, customer2])

        pending = await temp_file_service.get_pending_customers()
        assert len(pending) == 1
        assert pending[0].id == "test_001"

    async def test_get_high_priority_customers(self, temp_file_service):
        """Test getting high priority customers"""
        # Create customers with different priorities
        customer1 = Customer(
            id="test_001",
            name="High Priority",
            phone_number="5551234567",
            questions=["Hello"],
            created_at=datetime.now(),
            priority=1
        )
        customer2 = Customer(
            id="test_002",
            name="Low Priority",
            phone_number="5551234568",
            questions=["Hello"],
            created_at=datetime.now(),
            priority=5
        )

        await temp_file_service.write_customers([customer2, customer1])  # Add in reverse order

        high_priority = await temp_file_service.get_high_priority_customers()
        assert len(high_priority) == 2
        assert high_priority[0].id == "test_001"  # Should be first due to higher priority
        assert high_priority[1].id == "test_002"

    async def test_backup_files(self, temp_file_service, sample_customer, sample_call_record):
        """Test backup functionality"""
        # Create some data
        await temp_file_service.write_customers([sample_customer])
        await temp_file_service.add_call_record(sample_call_record)

        # Create backup
        success = await temp_file_service.backup_files()
        assert success is True

        # Check if backup files were created
        customers_file_dir = temp_file_service.customers_file.parent
        backup_files = list(customers_file_dir.glob("*backup_*.json"))
        assert len(backup_files) >= 2  # Should have at least customers and call_status backups

    async def test_get_call_statistics(self, temp_file_service, sample_customer):
        """Test call statistics calculation"""
        # Create sample call records
        record1 = CallRecord(
            customer_id="test_001",
            customer_name="John Doe",
            phone_number="+15551234567",
            call_status=CallStatus.COMPLETED,
            responses_recorded=2,
            total_questions=2,
            call_sid="CA111",
            started_at=datetime.now(),
            attempt_number=1
        )
        record2 = CallRecord(
            customer_id="test_002",
            customer_name="Jane Doe",
            phone_number="+15551234568",
            call_status=CallStatus.FAILED,
            responses_recorded=0,
            total_questions=2,
            call_sid="CA222",
            started_at=datetime.now(),
            attempt_number=1
        )

        await temp_file_service.write_call_records([record1, record2])
        await temp_file_service.write_customers([sample_customer])

        stats = await temp_file_service.get_call_statistics()

        assert stats["total_calls"] == 2
        assert stats["successful_calls"] == 1
        assert stats["failed_calls"] == 1
        assert stats["success_rate"] == 50.0
        assert stats["average_completion_rate"] == 100.0  # Only counting the successful call

    @patch('aiofiles.open')
    async def test_file_read_error_handling(self, mock_open, temp_file_service):
        """Test error handling when file operations fail"""
        # Mock file read to raise an exception
        mock_open.side_effect = Exception("File read error")

        customers = await temp_file_service.read_customers()
        assert customers == []

        call_records = await temp_file_service.read_call_records()
        assert call_records == []

    @patch('aiofiles.open')
    async def test_file_write_error_handling(self, mock_open, temp_file_service, sample_customer):
        """Test error handling when file write operations fail"""
        # Mock file write to raise an exception
        mock_open.side_effect = Exception("File write error")

        success = await temp_file_service.write_customers([sample_customer])
        assert success is False

    async def test_concurrent_access(self, temp_file_service, sample_customer):
        """Test concurrent file access with locks"""
        # Create multiple concurrent write operations
        tasks = []
        for i in range(5):
            customer = Customer(
                id=f"test_{i:03d}",
                name=f"Customer {i}",
                phone_number=f"555123456{i}",
                questions=["Hello"],
                created_at=datetime.now()
            )
            task = temp_file_service.write_customers([customer])
            tasks.append(task)

        # Run all tasks concurrently
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # At least one should succeed (due to file locking)
        success_count = sum(1 for result in results if result is True)
        assert success_count >= 1


async def test_webhooks_integration():
    """Test the integration between webhooks and file service"""
    from app.api.webhooks import _extract_customer_id_from_call

    # Create a temporary file service with test data
    with tempfile.TemporaryDirectory() as temp_dir:
        temp_path = Path(temp_dir)

        mock_settings = MagicMock()
        mock_settings.customers_file = temp_path / "customers.json"
        mock_settings.call_status_file = temp_path / "call_status.json"
        mock_settings.recordings_dir = temp_path / "recordings"

        with patch('app.services.file_service.settings', mock_settings):
            from app.services.file_service import file_service

            # Add test call record
            test_record = CallRecord(
                customer_id="webhook_test_001",
                customer_name="Webhook Test",
                phone_number="+15551234567",
                call_status=CallStatus.COMPLETED,
                call_sid="CA_webhook_test_123",
                started_at=datetime.now(),
                total_questions=2,
                attempt_number=1
            )

            await file_service.add_call_record(test_record)

            # Test extracting customer ID
            customer_id = await _extract_customer_id_from_call("CA_webhook_test_123")
            assert customer_id == "webhook_test_001"

            # Test with non-existent call SID
            customer_id = await _extract_customer_id_from_call("CA_non_existent")
            assert customer_id is None


if __name__ == "__main__":
    # Run tests with asyncio
    import unittest

    class AsyncTestRunner:
        async def run_tests(self):
            # Create test instance
            test_instance = TestFileService()

            # Get all test methods
            test_methods = [method for method in dir(test_instance)
                          if method.startswith('test_') and callable(getattr(test_instance, method))]

            print(f"🧪 Running {len(test_methods)} FileService tests...\n")

            passed = 0
            failed = 0

            for method_name in test_methods:
                try:
                    print(f"Running {method_name}...", end=" ")

                    # Create new fixtures for each test
                    with tempfile.TemporaryDirectory() as temp_dir:
                        temp_path = Path(temp_dir)
                        mock_settings = MagicMock()
                        mock_settings.customers_file = temp_path / "customers.json"
                        mock_settings.call_status_file = temp_path / "call_status.json"
                        mock_settings.recordings_dir = temp_path / "recordings"

                        with patch('app.services.file_service.settings', mock_settings):
                            service = FileService()

                            # Create fixtures
                            sample_customer = Customer(
                                id="test_001",
                                name="John Doe",
                                phone_number="5551234567",
                                email="john@example.com",
                                questions=["How are you?", "What's your favorite color?"],
                                priority=1,
                                created_at=datetime.now(),
                                attempts=0,
                                max_attempts=3
                            )

                            sample_call_record = CallRecord(
                                customer_id="test_001",
                                customer_name="John Doe",
                                phone_number="+15551234567",
                                call_status=CallStatus.COMPLETED,
                                call_duration=120,
                                responses_recorded=2,
                                total_questions=2,
                                call_sid="CA123456789",
                                started_at=datetime.now(),
                                completed_at=datetime.now(),
                                attempt_number=1
                            )

                            # Run the test method
                            test_method = getattr(test_instance, method_name)
                            if method_name == 'test_read_customers_empty_file':
                                await test_method(service)
                            elif method_name in ['test_write_and_read_customers', 'test_get_customer_by_id',
                                               'test_remove_customer', 'test_update_customer_attempts']:
                                await test_method(service, sample_customer)
                            elif method_name == 'test_read_call_records_empty':
                                await test_method(service)
                            elif method_name in ['test_write_and_read_call_records', 'test_add_call_record',
                                               'test_update_call_record']:
                                await test_method(service, sample_call_record)
                            elif method_name in ['test_get_pending_customers', 'test_get_high_priority_customers']:
                                await test_method(service)
                            elif method_name == 'test_backup_files':
                                await test_method(service, sample_customer, sample_call_record)
                            elif method_name == 'test_get_call_statistics':
                                await test_method(service, sample_customer)
                            elif method_name in ['test_file_read_error_handling', 'test_file_write_error_handling']:
                                await test_method(service)
                            elif method_name == 'test_concurrent_access':
                                await test_method(service, sample_customer)

                    print("✅ PASSED")
                    passed += 1

                except Exception as e:
                    print(f"❌ FAILED: {e}")
                    failed += 1

            # Run webhook integration test
            try:
                print("Running test_webhooks_integration...", end=" ")
                await test_webhooks_integration()
                print("✅ PASSED")
                passed += 1
            except Exception as e:
                print(f"❌ FAILED: {e}")
                failed += 1

            print(f"\n📊 Test Results:")
            print(f"✅ Passed: {passed}")
            print(f"❌ Failed: {failed}")
            print(f"📈 Success Rate: {(passed / (passed + failed)) * 100:.1f}%")

            return failed == 0

    async def main():
        runner = AsyncTestRunner()
        success = await runner.run_tests()
        return success

    success = asyncio.run(main())
    sys.exit(0 if success else 1)