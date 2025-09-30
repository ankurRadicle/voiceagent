import json
import aiofiles
import asyncio
from typing import List, Optional, Dict, Any
from datetime import datetime
from pathlib import Path
from app.models.customer import Customer
from app.models.call_status import CallRecord
from app.config.settings import settings
import logging

logger = logging.getLogger(__name__)


class FileService:
    def __init__(self):
        self.customers_file = Path(settings.customers_file)
        self.call_status_file = Path(settings.call_status_file)
        self.recordings_dir = Path(settings.recordings_dir)
        
        # Create directories if they don't exist
        self.customers_file.parent.mkdir(parents=True, exist_ok=True)
        self.call_status_file.parent.mkdir(parents=True, exist_ok=True)
        self.recordings_dir.mkdir(parents=True, exist_ok=True)
        
        # File locks for concurrent access
        self._customers_lock = asyncio.Lock()
        self._call_status_lock = asyncio.Lock()

    async def read_customers(self) -> List[Customer]:
        """Read all customers from JSON file"""
        async with self._customers_lock:
            try:
                if not self.customers_file.exists():
                    return []
                
                async with aiofiles.open(self.customers_file, 'r', encoding='utf-8') as f:
                    content = await f.read()
                    data = json.loads(content)
                    
                return [Customer(**customer_data) for customer_data in data]
            except Exception as e:
                logger.error(f"Error reading customers file: {e}")
                return []

    async def write_customers(self, customers: List[Customer]) -> bool:
        """Write customers list to JSON file"""
        async with self._customers_lock:
            try:
                # Convert customers to dict format
                customers_data = [customer.dict() for customer in customers]
                
                # Write to file
                async with aiofiles.open(self.customers_file, 'w', encoding='utf-8') as f:
                    await f.write(json.dumps(customers_data, indent=2, default=str, ensure_ascii=False))
                
                logger.info(f"Successfully wrote {len(customers)} customers to file")
                return True
            except Exception as e:
                logger.error(f"Error writing customers file: {e}")
                return False

    async def get_customer_by_id(self, customer_id: str) -> Optional[Customer]:
        """Get a specific customer by ID"""
        customers = await self.read_customers()
        for customer in customers:
            if customer.id == customer_id:
                return customer
        return None

    async def remove_customer(self, customer_id: str) -> bool:
        """Remove a customer from the customers file"""
        customers = await self.read_customers()
        original_count = len(customers)
        
        customers = [c for c in customers if c.id != customer_id]
        
        if len(customers) < original_count:
            success = await self.write_customers(customers)
            if success:
                logger.info(f"Removed customer {customer_id}")
            return success
        
        logger.warning(f"Customer {customer_id} not found for removal")
        return False

    async def update_customer_attempts(self, customer_id: str) -> bool:
        """Increment the attempt count for a customer"""
        customers = await self.read_customers()
        
        for customer in customers:
            if customer.id == customer_id:
                customer.increment_attempts()
                return await self.write_customers(customers)
        
        logger.warning(f"Customer {customer_id} not found for attempt update")
        return False

    async def read_call_records(self) -> List[CallRecord]:
        """Read all call records from JSON file"""
        async with self._call_status_lock:
            try:
                if not self.call_status_file.exists():
                    return []
                
                async with aiofiles.open(self.call_status_file, 'r', encoding='utf-8') as f:
                    content = await f.read()
                    data = json.loads(content)
                    
                return [CallRecord(**record_data) for record_data in data]
            except Exception as e:
                logger.error(f"Error reading call status file: {e}")
                return []

    async def write_call_records(self, call_records: List[CallRecord]) -> bool:
        """Write call records list to JSON file"""
        async with self._call_status_lock:
            try:
                # Convert call records to dict format
                records_data = [record.dict() for record in call_records]
                
                # Write to file
                async with aiofiles.open(self.call_status_file, 'w', encoding='utf-8') as f:
                    await f.write(json.dumps(records_data, indent=2, default=str, ensure_ascii=False))
                
                logger.info(f"Successfully wrote {len(call_records)} call records to file")
                return True
            except Exception as e:
                logger.error(f"Error writing call status file: {e}")
                return False

    async def add_call_record(self, call_record: CallRecord) -> bool:
        """Add a new call record"""
        call_records = await self.read_call_records()
        call_records.append(call_record)
        return await self.write_call_records(call_records)

    async def update_call_record(self, customer_id: str, call_sid: str, updates: Dict[str, Any]) -> bool:
        """Update an existing call record"""
        call_records = await self.read_call_records()
        
        for record in call_records:
            if record.customer_id == customer_id and record.call_sid == call_sid:
                # Update the record with new data
                for key, value in updates.items():
                    if hasattr(record, key):
                        setattr(record, key, value)
                
                return await self.write_call_records(call_records)
        
        logger.warning(f"Call record not found for customer {customer_id}, call_sid {call_sid}")
        return False

    async def get_pending_customers(self) -> List[Customer]:
        """Get customers who haven't exceeded max attempts"""
        customers = await self.read_customers()
        return [c for c in customers if c.can_attempt_call()]

    async def get_high_priority_customers(self) -> List[Customer]:
        """Get customers sorted by priority (1 = highest priority)"""
        customers = await self.get_pending_customers()
        return sorted(customers, key=lambda x: (x.priority, x.created_at))

    async def backup_files(self) -> bool:
        """Create backup copies of data files"""
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            # Backup customers file
            if self.customers_file.exists():
                backup_customers = self.customers_file.with_name(f"customers_backup_{timestamp}.json")
                async with aiofiles.open(self.customers_file, 'r') as src:
                    content = await src.read()
                async with aiofiles.open(backup_customers, 'w') as dst:
                    await dst.write(content)
            
            # Backup call status file
            if self.call_status_file.exists():
                backup_call_status = self.call_status_file.with_name(f"call_status_backup_{timestamp}.json")
                async with aiofiles.open(self.call_status_file, 'r') as src:
                    content = await src.read()
                async with aiofiles.open(backup_call_status, 'w') as dst:
                    await dst.write(content)
            
            logger.info(f"Backup created with timestamp {timestamp}")
            return True
        except Exception as e:
            logger.error(f"Error creating backup: {e}")
            return False

    async def get_call_statistics(self) -> Dict[str, Any]:
        """Get call statistics and summary"""
        call_records = await self.read_call_records()
        customers = await self.read_customers()
        
        if not call_records:
            return {
                "total_calls": 0,
                "successful_calls": 0,
                "failed_calls": 0,
                "pending_customers": len(customers),
                "success_rate": 0.0,
                "average_completion_rate": 0.0
            }
        
        successful_calls = len([r for r in call_records if r.is_successful])
        failed_calls = len(call_records) - successful_calls
        
        # Calculate average completion rate
        completion_rates = [r.completion_rate for r in call_records if r.total_questions > 0]
        avg_completion_rate = sum(completion_rates) / len(completion_rates) if completion_rates else 0.0
        
        return {
            "total_calls": len(call_records),
            "successful_calls": successful_calls,
            "failed_calls": failed_calls,
            "pending_customers": len(customers),
            "success_rate": (successful_calls / len(call_records)) * 100 if call_records else 0.0,
            "average_completion_rate": avg_completion_rate
        }


# Global instance
file_service = FileService()