from fastapi import APIRouter, HTTPException, Depends, Query
from fastapi.responses import StreamingResponse, FileResponse
from typing import List, Optional, Dict, Any
from datetime import datetime
import logging
from pathlib import Path
import mimetypes

from app.models.customer import Customer, CustomerCreate, CustomerUpdate
from app.models.call_status import CallRecord, CallSummary
from app.services.file_service import file_service
from app.services.twilio_service import twilio_service
from app.services.audio_service import audio_service
from app.services.transcription_service import transcription_service
from app.utils.language_support import LanguageSupport

logger = logging.getLogger(__name__)

router = APIRouter()


# Customer Management Endpoints
@router.get("/customers", response_model=List[Customer])
async def get_customers(
    pending_only: bool = Query(False, description="Return only customers who can still be called")
):
    """Get all customers or only pending ones"""
    try:
        if pending_only:
            customers = await file_service.get_pending_customers()
        else:
            customers = await file_service.read_customers()
        
        return customers
    except Exception as e:
        logger.error(f"Error fetching customers: {e}")
        raise HTTPException(status_code=500, detail="Error fetching customers")


@router.get("/customers/{customer_id}", response_model=Customer)
async def get_customer(customer_id: str):
    """Get a specific customer by ID"""
    customer = await file_service.get_customer_by_id(customer_id)
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")
    return customer


@router.post("/customers", response_model=Dict[str, str])
async def create_customer(customer_data: CustomerCreate):
    """Create a new customer"""
    try:
        # Generate a unique ID
        import uuid
        customer_id = f"cust_{uuid.uuid4().hex[:8]}"
        
        # Create customer object
        customer = Customer(
            id=customer_id,
            created_at=datetime.now(),
            **customer_data.dict()
        )
        
        # Add to customers list
        customers = await file_service.read_customers()
        customers.append(customer)
        
        success = await file_service.write_customers(customers)
        if not success:
            raise HTTPException(status_code=500, detail="Failed to save customer")
        
        return {"message": "Customer created successfully", "customer_id": customer_id}
    
    except Exception as e:
        logger.error(f"Error creating customer: {e}")
        raise HTTPException(status_code=500, detail="Error creating customer")


@router.delete("/customers/{customer_id}")
async def delete_customer(customer_id: str):
    """Delete a customer"""
    success = await file_service.remove_customer(customer_id)
    if not success:
        raise HTTPException(status_code=404, detail="Customer not found")
    
    return {"message": "Customer deleted successfully"}


# Call Management Endpoints
@router.post("/call/customer/{customer_id}")
async def call_customer(customer_id: str):
    """Initiate a call to a specific customer"""
    try:
        # Get customer
        customer = await file_service.get_customer_by_id(customer_id)
        if not customer:
            raise HTTPException(status_code=404, detail="Customer not found")
        
        # Check if customer can be called
        if not customer.can_attempt_call():
            raise HTTPException(
                status_code=400, 
                detail=f"Customer has exceeded maximum attempts ({customer.max_attempts})"
            )
        
        # Initiate call
        call_sid = await twilio_service.initiate_call(customer)
        if not call_sid:
            raise HTTPException(status_code=500, detail="Failed to initiate call")
        
        return {
            "message": "Call initiated successfully",
            "customer_id": customer_id,
            "call_sid": call_sid
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error initiating call for customer {customer_id}: {e}")
        raise HTTPException(status_code=500, detail="Error initiating call")


@router.post("/call/bulk")
async def bulk_call_customers(
    max_calls: int = Query(10, ge=1, le=50, description="Maximum number of calls to initiate")
):
    """Initiate calls to multiple high-priority customers"""
    try:
        result = await twilio_service.bulk_call_customers(max_calls)
        return result
    except Exception as e:
        logger.error(f"Error in bulk calling: {e}")
        raise HTTPException(status_code=500, detail="Error initiating bulk calls")


@router.get("/call/status")
async def get_call_status():
    """Get overview of call status and statistics"""
    try:
        statistics = await file_service.get_call_statistics()
        return statistics
    except Exception as e:
        logger.error(f"Error getting call status: {e}")
        raise HTTPException(status_code=500, detail="Error fetching call status")


# Call Records Endpoints
@router.get("/call-records", response_model=List[CallRecord])
async def get_call_records(
    customer_id: Optional[str] = Query(None, description="Filter by customer ID"),
    limit: Optional[int] = Query(None, ge=1, le=1000, description="Limit number of records")
):
    """Get call records, optionally filtered by customer"""
    try:
        call_records = await file_service.read_call_records()
        
        # Filter by customer if specified
        if customer_id:
            call_records = [r for r in call_records if r.customer_id == customer_id]
        
        # Sort by started_at (newest first)
        call_records.sort(key=lambda x: x.started_at, reverse=True)
        
        # Apply limit if specified
        if limit:
            call_records = call_records[:limit]
        
        return call_records
    except Exception as e:
        logger.error(f"Error fetching call records: {e}")
        raise HTTPException(status_code=500, detail="Error fetching call records")


@router.get("/call-records/{call_sid}", response_model=CallRecord)
async def get_call_record(call_sid: str):
    """Get a specific call record by call SID"""
    try:
        call_records = await file_service.read_call_records()
        
        for record in call_records:
            if record.call_sid == call_sid:
                return record
        
        raise HTTPException(status_code=404, detail="Call record not found")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching call record {call_sid}: {e}")
        raise HTTPException(status_code=500, detail="Error fetching call record")


# Audio/Recording Endpoints
@router.get("/recordings")
async def get_recordings(
    customer_id: Optional[str] = Query(None, description="Filter recordings by customer ID")
):
    """Get list of audio recordings"""
    try:
        recordings = await audio_service.list_recordings(customer_id)
        return recordings
    except Exception as e:
        logger.error(f"Error fetching recordings: {e}")
        raise HTTPException(status_code=500, detail="Error fetching recordings")


@router.get("/recordings/{filename}")
async def get_recording_info(filename: str):
    """Get information about a specific recording"""
    try:
        recording_info = await audio_service.get_recording_info(filename)
        if not recording_info:
            raise HTTPException(status_code=404, detail="Recording not found")
        
        return recording_info
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching recording info for {filename}: {e}")
        raise HTTPException(status_code=500, detail="Error fetching recording info")


@router.delete("/recordings/{filename}")
async def delete_recording(filename: str):
    """Delete a specific recording file"""
    try:
        success = await audio_service.delete_recording(filename)
        if not success:
            raise HTTPException(status_code=404, detail="Recording not found")
        
        return {"message": "Recording deleted successfully"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting recording {filename}: {e}")
        raise HTTPException(status_code=500, detail="Error deleting recording")


@router.post("/recordings/cleanup")
async def cleanup_recordings(
    days_old: int = Query(30, ge=1, description="Delete recordings older than this many days")
):
    """Clean up old recordings"""
    try:
        result = await audio_service.cleanup_old_recordings(days_old)
        return result
    except Exception as e:
        logger.error(f"Error cleaning up recordings: {e}")
        raise HTTPException(status_code=500, detail="Error cleaning up recordings")


@router.get("/recordings/{filename}/download")
async def download_recording(filename: str):
    """Download a specific recording file"""
    try:
        file_path = Path(audio_service.recordings_dir) / filename
        
        if not file_path.exists():
            raise HTTPException(status_code=404, detail="Recording file not found")
        
        # Determine media type
        media_type = mimetypes.guess_type(str(file_path))[0] or "application/octet-stream"
        
        return FileResponse(
            path=str(file_path),
            media_type=media_type,
            filename=filename,
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error downloading recording {filename}: {e}")
        raise HTTPException(status_code=500, detail="Error downloading recording")


@router.get("/recordings/{filename}/stream")
async def stream_recording(filename: str):
    """Stream a recording file for playback"""
    try:
        file_path = Path(audio_service.recordings_dir) / filename
        
        if not file_path.exists():
            raise HTTPException(status_code=404, detail="Recording file not found")
        
        # Determine media type
        media_type = mimetypes.guess_type(str(file_path))[0] or "audio/wav"
        
        def iter_file():
            with open(file_path, 'rb') as file:
                while chunk := file.read(8192):
                    yield chunk
        
        return StreamingResponse(
            iter_file(), 
            media_type=media_type,
            headers={
                "Accept-Ranges": "bytes",
                "Content-Length": str(file_path.stat().st_size)
            }
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error streaming recording {filename}: {e}")
        raise HTTPException(status_code=500, detail="Error streaming recording")


@router.post("/recordings/{filename}/analyze")
async def analyze_recording(filename: str):
    """Analyze a recording file for quality and features"""
    try:
        file_path = Path(audio_service.recordings_dir) / filename
        
        if not file_path.exists():
            raise HTTPException(status_code=404, detail="Recording file not found")
        
        # Validate audio quality
        quality_metrics = await audio_service.validate_audio_quality(file_path)
        
        # Extract audio features
        audio_features = await audio_service.extract_audio_features(file_path)
        
        return {
            "filename": filename,
            "quality_metrics": quality_metrics,
            "audio_features": audio_features,
            "analysis_timestamp": datetime.now().isoformat()
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error analyzing recording {filename}: {e}")
        raise HTTPException(status_code=500, detail="Error analyzing recording")


@router.post("/recordings/{filename}/enhance")
async def enhance_recording(filename: str):
    """Enhance a recording file quality"""
    try:
        file_path = Path(audio_service.recordings_dir) / filename
        
        if not file_path.exists():
            raise HTTPException(status_code=404, detail="Recording file not found")
        
        enhanced_file = await audio_service.enhance_audio(file_path)
        
        if not enhanced_file:
            raise HTTPException(status_code=500, detail="Failed to enhance recording")
        
        return {
            "message": "Recording enhanced successfully",
            "original_file": filename,
            "enhanced_file": enhanced_file.name,
            "enhanced_path": str(enhanced_file)
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error enhancing recording {filename}: {e}")
        raise HTTPException(status_code=500, detail="Error enhancing recording")


@router.post("/recordings/{filename}/convert")
async def convert_recording(
    filename: str,
    output_format: str = Query("wav", description="Output format (wav, mp3, m4a)"),
    sample_rate: int = Query(16000, description="Sample rate in Hz"),
    channels: int = Query(1, description="Number of channels")
):
    """Convert a recording to different format"""
    try:
        file_path = Path(audio_service.recordings_dir) / filename
        
        if not file_path.exists():
            raise HTTPException(status_code=404, detail="Recording file not found")
        
        converted_file = await audio_service.convert_audio_format(
            file_path, output_format, sample_rate, channels
        )
        
        if not converted_file:
            raise HTTPException(status_code=500, detail="Failed to convert recording")
        
        return {
            "message": "Recording converted successfully",
            "original_file": filename,
            "converted_file": converted_file.name,
            "converted_path": str(converted_file),
            "format": output_format,
            "sample_rate": sample_rate,
            "channels": channels
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error converting recording {filename}: {e}")
        raise HTTPException(status_code=500, detail="Error converting recording")


# Transcription Endpoints
@router.post("/recordings/{filename}/transcribe")
async def transcribe_recording(
    filename: str,
    engine: str = Query("google", description="Transcription engine (google, whisper, azure)")
):
    """Transcribe a recording file to text"""
    try:
        file_path = Path(audio_service.recordings_dir) / filename
        
        if not file_path.exists():
            raise HTTPException(status_code=404, detail="Recording file not found")
        
        result = await transcription_service.transcribe_audio(file_path, engine)
        
        return {
            "filename": filename,
            "transcription_result": result,
            "transcription_timestamp": datetime.now().isoformat()
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error transcribing recording {filename}: {e}")
        raise HTTPException(status_code=500, detail="Error transcribing recording")


@router.post("/transcriptions/analyze")
async def analyze_transcription(
    transcript: str = Query(..., description="Text transcript to analyze")
):
    """Analyze a transcript for sentiment, keywords, and insights"""
    try:
        analysis = await transcription_service.analyze_transcript(transcript)
        return {
            "transcript": transcript,
            "analysis": analysis,
            "analysis_timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        logger.error(f"Error analyzing transcript: {e}")
        raise HTTPException(status_code=500, detail="Error analyzing transcript")


@router.get("/customers/{customer_id}/transcription-summary")
async def get_customer_transcription_summary(customer_id: str):
    """Get comprehensive transcription summary for a customer"""
    try:
        # Get customer's recordings
        recordings = await audio_service.list_recordings(customer_id)
        
        if recordings["count"] == 0:
            return {
                "customer_id": customer_id,
                "message": "No recordings found for this customer",
                "total_files": 0
            }
        
        # Get file paths
        audio_files = [
            Path(audio_service.recordings_dir) / recording["filename"]
            for recording in recordings["recordings"]
        ]
        
        # Get transcription summary
        summary = await transcription_service.get_transcription_summary(customer_id, audio_files)
        
        return summary
    except Exception as e:
        logger.error(f"Error getting transcription summary for customer {customer_id}: {e}")
        raise HTTPException(status_code=500, detail="Error getting transcription summary")


@router.post("/transcriptions/bulk")
async def bulk_transcribe_recordings(
    customer_ids: Optional[List[str]] = Query(None, description="Customer IDs to transcribe (all if not specified)"),
    engine: str = Query("google", description="Transcription engine to use")
):
    """Bulk transcribe recordings for multiple customers"""
    try:
        results = []
        
        if customer_ids:
            # Transcribe specific customers
            for customer_id in customer_ids:
                recordings = await audio_service.list_recordings(customer_id)
                if recordings["count"] > 0:
                    audio_files = [
                        Path(audio_service.recordings_dir) / recording["filename"]
                        for recording in recordings["recordings"]
                    ]
                    summary = await transcription_service.get_transcription_summary(customer_id, audio_files)
                    results.append(summary)
        else:
            # Get all recordings and group by customer
            all_recordings = await audio_service.list_recordings()
            customer_files = {}
            
            for recording in all_recordings["recordings"]:
                # Extract customer ID from filename (assumes format: customerID_qX_recordingSID.ext)
                filename_parts = recording["filename"].split('_')
                if len(filename_parts) >= 2:
                    cust_id = filename_parts[0]
                    if cust_id not in customer_files:
                        customer_files[cust_id] = []
                    customer_files[cust_id].append(Path(audio_service.recordings_dir) / recording["filename"])
            
            # Process each customer
            for customer_id, audio_files in customer_files.items():
                summary = await transcription_service.get_transcription_summary(customer_id, audio_files)
                results.append(summary)
        
        return {
            "bulk_transcription_results": results,
            "total_customers_processed": len(results),
            "engine_used": engine,
            "processing_timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error in bulk transcription: {e}")
        raise HTTPException(status_code=500, detail="Error in bulk transcription")


# System Management Endpoints
@router.get("/storage/stats")
async def get_storage_stats():
    """Get storage statistics for recordings"""
    try:
        stats = audio_service.get_storage_stats()
        return stats
    except Exception as e:
        logger.error(f"Error getting storage stats: {e}")
        raise HTTPException(status_code=500, detail="Error getting storage stats")


@router.post("/system/backup")
async def create_backup():
    """Create backup of data files"""
    try:
        success = await file_service.backup_files()
        if not success:
            raise HTTPException(status_code=500, detail="Failed to create backup")
        
        return {"message": "Backup created successfully"}
    except Exception as e:
        logger.error(f"Error creating backup: {e}")
        raise HTTPException(status_code=500, detail="Error creating backup")


# Dashboard/Summary Endpoints
@router.get("/dashboard")
async def get_dashboard():
    """Get dashboard data with overview statistics"""
    try:
        # Get statistics
        call_stats = await file_service.get_call_statistics()
        
        # Get pending customers
        pending_customers = await file_service.get_pending_customers()
        
        # Get recent call records (last 10)
        recent_calls = await file_service.read_call_records()
        recent_calls.sort(key=lambda x: x.started_at, reverse=True)
        recent_calls = recent_calls[:10]
        
        # Get storage stats
        storage_stats = audio_service.get_storage_stats()
        
        return {
            "call_statistics": call_stats,
            "pending_customers_count": len(pending_customers),
            "recent_calls": recent_calls,
            "storage_stats": storage_stats,
            "system_status": "operational"
        }
    except Exception as e:
        logger.error(f"Error getting dashboard data: {e}")
        raise HTTPException(status_code=500, detail="Error fetching dashboard data")


# Advanced Recording Management
@router.post("/recordings/batch-process")
async def batch_process_recordings(
    customer_ids: Optional[List[str]] = Query(None, description="Customer IDs to process"),
    operations: List[str] = Query(["analyze", "enhance"], description="Operations: analyze, enhance, convert, transcribe")
):
    """Batch process multiple recordings with various operations"""
    try:
        results = []
        processed_count = 0
        failed_count = 0
        
        # Get recordings to process
        if customer_ids:
            recordings_to_process = []
            for customer_id in customer_ids:
                customer_recordings = await audio_service.list_recordings(customer_id)
                recordings_to_process.extend([
                    {"filename": r["filename"], "customer_id": customer_id}
                    for r in customer_recordings["recordings"]
                ])
        else:
            all_recordings = await audio_service.list_recordings()
            recordings_to_process = []
            for recording in all_recordings["recordings"]:
                # Extract customer ID from filename
                filename_parts = recording["filename"].split('_')
                customer_id = filename_parts[0] if len(filename_parts) >= 2 else "unknown"
                recordings_to_process.append({
                    "filename": recording["filename"], 
                    "customer_id": customer_id
                })
        
        # Process each recording
        for recording_info in recordings_to_process:
            filename = recording_info["filename"]
            file_path = Path(audio_service.recordings_dir) / filename
            
            if not file_path.exists():
                results.append({
                    "filename": filename,
                    "customer_id": recording_info["customer_id"],
                    "success": False,
                    "error": "File not found"
                })
                failed_count += 1
                continue
            
            recording_result = {
                "filename": filename,
                "customer_id": recording_info["customer_id"],
                "success": True,
                "operations_performed": [],
                "errors": []
            }
            
            # Perform requested operations
            if "analyze" in operations:
                try:
                    quality_metrics = await audio_service.validate_audio_quality(file_path)
                    audio_features = await audio_service.extract_audio_features(file_path)
                    recording_result["quality_analysis"] = quality_metrics
                    recording_result["audio_features"] = audio_features
                    recording_result["operations_performed"].append("analyze")
                except Exception as e:
                    recording_result["errors"].append(f"Analysis failed: {str(e)}")
            
            if "enhance" in operations:
                try:
                    enhanced_file = await audio_service.enhance_audio(file_path)
                    if enhanced_file:
                        recording_result["enhanced_file"] = str(enhanced_file)
                        recording_result["operations_performed"].append("enhance")
                    else:
                        recording_result["errors"].append("Enhancement failed")
                except Exception as e:
                    recording_result["errors"].append(f"Enhancement failed: {str(e)}")
            
            if "convert" in operations:
                try:
                    converted_file = await audio_service.convert_audio_format(file_path, "wav")
                    if converted_file:
                        recording_result["converted_file"] = str(converted_file)
                        recording_result["operations_performed"].append("convert")
                    else:
                        recording_result["errors"].append("Conversion failed")
                except Exception as e:
                    recording_result["errors"].append(f"Conversion failed: {str(e)}")
            
            if "transcribe" in operations:
                try:
                    transcription_result = await transcription_service.transcribe_audio(file_path)
                    recording_result["transcription"] = transcription_result
                    recording_result["operations_performed"].append("transcribe")
                except Exception as e:
                    recording_result["errors"].append(f"Transcription failed: {str(e)}")
            
            results.append(recording_result)
            
            if recording_result["errors"]:
                failed_count += 1
            else:
                processed_count += 1
        
        return {
            "batch_processing_summary": {
                "total_recordings": len(recordings_to_process),
                "processed_successfully": processed_count,
                "failed": failed_count,
                "operations_requested": operations
            },
            "detailed_results": results,
            "processing_timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error in batch processing: {e}")
        raise HTTPException(status_code=500, detail="Error in batch processing")


@router.get("/analytics/recordings")
async def get_recording_analytics():
    """Get comprehensive analytics for all recordings"""
    try:
        all_recordings = await audio_service.list_recordings()
        
        if all_recordings["count"] == 0:
            return {
                "message": "No recordings found for analysis",
                "analytics": {
                    "total_recordings": 0,
                    "total_duration": 0,
                    "average_quality": 0,
                    "quality_distribution": {}
                }
            }
        
        # Analyze each recording
        analytics_data = []
        total_duration = 0
        quality_scores = []
        file_sizes = []
        customer_stats = {}
        
        for recording in all_recordings["recordings"]:
            file_path = Path(audio_service.recordings_dir) / recording["filename"]
            
            if file_path.exists():
                try:
                    # Extract customer ID
                    customer_id = recording["filename"].split('_')[0]
                    
                    # Quality analysis
                    quality_metrics = await audio_service.validate_audio_quality(file_path)
                    audio_features = await audio_service.extract_audio_features(file_path)
                    
                    # Collect data
                    duration = quality_metrics.get("duration_seconds", 0)
                    quality_score = quality_metrics.get("quality_score", 0)
                    
                    total_duration += duration
                    quality_scores.append(quality_score)
                    file_sizes.append(recording["size_bytes"])
                    
                    # Customer stats
                    if customer_id not in customer_stats:
                        customer_stats[customer_id] = {
                            "recording_count": 0,
                            "total_duration": 0,
                            "average_quality": 0,
                            "quality_scores": []
                        }
                    
                    customer_stats[customer_id]["recording_count"] += 1
                    customer_stats[customer_id]["total_duration"] += duration
                    customer_stats[customer_id]["quality_scores"].append(quality_score)
                    
                    analytics_data.append({
                        "filename": recording["filename"],
                        "customer_id": customer_id,
                        "duration": duration,
                        "quality_score": quality_score,
                        "quality_rating": quality_metrics.get("quality_rating", "unknown"),
                        "file_size": recording["size_bytes"],
                        "sample_rate": audio_features.get("sample_rate", 0),
                        "silence_ratio": audio_features.get("silence_ratio", 0)
                    })
                    
                except Exception as e:
                    logger.error(f"Error analyzing {recording['filename']}: {e}")
        
        # Calculate customer averages
        for customer_id, stats in customer_stats.items():
            if stats["quality_scores"]:
                stats["average_quality"] = sum(stats["quality_scores"]) / len(stats["quality_scores"])
        
        # Overall analytics
        avg_quality = sum(quality_scores) / len(quality_scores) if quality_scores else 0
        avg_file_size = sum(file_sizes) / len(file_sizes) if file_sizes else 0
        
        # Quality distribution
        quality_distribution = {
            "excellent": sum(1 for q in quality_scores if q >= 90),
            "good": sum(1 for q in quality_scores if 75 <= q < 90),
            "fair": sum(1 for q in quality_scores if 60 <= q < 75),
            "poor": sum(1 for q in quality_scores if 40 <= q < 60),
            "unacceptable": sum(1 for q in quality_scores if q < 40)
        }
        
        return {
            "analytics_summary": {
                "total_recordings": len(analytics_data),
                "total_duration_seconds": round(total_duration, 2),
                "total_duration_hours": round(total_duration / 3600, 2),
                "average_quality_score": round(avg_quality, 2),
                "average_file_size_mb": round(avg_file_size / (1024*1024), 2),
                "quality_distribution": quality_distribution,
                "total_customers": len(customer_stats)
            },
            "customer_statistics": customer_stats,
            "detailed_recording_data": analytics_data,
            "analysis_timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error generating recording analytics: {e}")
        raise HTTPException(status_code=500, detail="Error generating recording analytics")


@router.get("/analytics/quality-trends")
async def get_quality_trends():
    """Get quality trends over time for recordings"""
    try:
        all_recordings = await audio_service.list_recordings()
        
        if all_recordings["count"] == 0:
            return {"message": "No recordings found for trend analysis"}
        
        # Group recordings by date and analyze quality trends
        daily_stats = {}
        
        for recording in all_recordings["recordings"]:
            file_path = Path(audio_service.recordings_dir) / recording["filename"]
            
            if file_path.exists():
                try:
                    # Get file creation date
                    creation_time = datetime.fromtimestamp(recording["created_at"])
                    date_key = creation_time.strftime("%Y-%m-%d")
                    
                    # Analyze quality
                    quality_metrics = await audio_service.validate_audio_quality(file_path)
                    quality_score = quality_metrics.get("quality_score", 0)
                    duration = quality_metrics.get("duration_seconds", 0)
                    
                    if date_key not in daily_stats:
                        daily_stats[date_key] = {
                            "date": date_key,
                            "recording_count": 0,
                            "quality_scores": [],
                            "total_duration": 0,
                            "average_quality": 0
                        }
                    
                    daily_stats[date_key]["recording_count"] += 1
                    daily_stats[date_key]["quality_scores"].append(quality_score)
                    daily_stats[date_key]["total_duration"] += duration
                    
                except Exception as e:
                    logger.error(f"Error analyzing trend for {recording['filename']}: {e}")
        
        # Calculate daily averages
        trend_data = []
        for date_key, stats in sorted(daily_stats.items()):
            if stats["quality_scores"]:
                stats["average_quality"] = sum(stats["quality_scores"]) / len(stats["quality_scores"])
                trend_data.append({
                    "date": stats["date"],
                    "recording_count": stats["recording_count"],
                    "average_quality": round(stats["average_quality"], 2),
                    "total_duration_minutes": round(stats["total_duration"] / 60, 2)
                })
        
        # Overall trends
        if len(trend_data) > 1:
            quality_trend = "improving" if trend_data[-1]["average_quality"] > trend_data[0]["average_quality"] else "declining"
            volume_trend = "increasing" if trend_data[-1]["recording_count"] > trend_data[0]["recording_count"] else "decreasing"
        else:
            quality_trend = "stable"
            volume_trend = "stable"
        
        return {
            "quality_trends": {
                "daily_data": trend_data,
                "overall_quality_trend": quality_trend,
                "overall_volume_trend": volume_trend,
                "date_range": {
                    "start_date": trend_data[0]["date"] if trend_data else None,
                    "end_date": trend_data[-1]["date"] if trend_data else None,
                    "total_days": len(trend_data)
                }
            },
            "analysis_timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error generating quality trends: {e}")
        raise HTTPException(status_code=500, detail="Error generating quality trends")


# Debug/Testing Endpoints
@router.post("/debug/transcribe-audio")
async def debug_transcribe_audio(
    audio_file_path: str = Query(..., description="Path to audio file to transcribe"),
    test_mode: bool = Query(False, description="Use test configuration")
):
    """Debug endpoint to test transcribe_audio function directly"""
    try:
        from pathlib import Path
        from app.tools.crewai_tools import transcribe_audio
        from app.config.provider_config import provider_config
        import json

        logger.info(f"Debug transcribe_audio called with path: {audio_file_path}")

        # Validate file exists
        file_path = Path(audio_file_path)
        if not file_path.exists():
            return {
                "success": False,
                "error": "File not found",
                "file_path": str(file_path),
                "file_exists": False
            }

        # Get provider configuration
        config_info = {
            "transcription_provider": provider_config.transcription_provider.value,
            "llm_provider": provider_config.llm_provider.value,
            "novita_api_key_set": bool(provider_config.novita_api_key),
            "openai_api_key_set": bool(provider_config.openai_api_key),
            "transcription_config": provider_config.get_transcription_config() if provider_config.novita_api_key or provider_config.openai_api_key else "No API keys configured"
        }

        # Test the transcription function
        try:
            result = transcribe_audio.func(str(file_path))
            logger.info(f"Transcription result: {result}")

            return {
                "success": True,
                "transcription_result": result,
                "file_info": {
                    "path": str(file_path),
                    "exists": True,
                    "size_bytes": file_path.stat().st_size,
                    "name": file_path.name
                },
                "provider_config": config_info,
                "debug_timestamp": datetime.now().isoformat()
            }

        except Exception as transcription_error:
            logger.error(f"Transcription function error: {transcription_error}")
            return {
                "success": False,
                "transcription_error": str(transcription_error),
                "error_type": type(transcription_error).__name__,
                "file_info": {
                    "path": str(file_path),
                    "exists": True,
                    "size_bytes": file_path.stat().st_size,
                    "name": file_path.name
                },
                "provider_config": config_info,
                "debug_timestamp": datetime.now().isoformat()
            }

    except Exception as e:
        logger.error(f"Debug endpoint error: {e}")
        return {
            "success": False,
            "error": str(e),
            "error_type": type(e).__name__,
            "debug_timestamp": datetime.now().isoformat()
        }


@router.post("/debug/test-deepgram-api")
async def debug_test_deepgram_api():
    """Debug endpoint to test Deepgram transcription API connectivity"""
    try:
        from app.providers.deepgram_provider import DeepgramProvider
        from app.config.provider_config import provider_config
        import asyncio

        if not provider_config.deepgram_api_key:
            return {
                "success": False,
                "error": "Deepgram API key not configured",
                "api_key_set": False
            }

        # Test provider initialization
        try:
            provider = DeepgramProvider(
                api_key=provider_config.deepgram_api_key,
                model_config={
                    'model': provider_config.deepgram_model,
                    'language': provider_config.deepgram_language,
                    'timeout': 30
                }
            )

            # Test health check
            health_result = await provider.health_check()
            await provider.client.aclose()

            return {
                "success": True,
                "api_key_set": True,
                "provider_initialized": True,
                "health_check": health_result,
                "config": {
                    "model": provider.model_config['model'],
                    "language": provider.model_config['language'],
                    "base_url": provider.base_url
                },
                "debug_timestamp": datetime.now().isoformat()
            }

        except Exception as provider_error:
            return {
                "success": False,
                "error": str(provider_error),
                "error_type": type(provider_error).__name__,
                "api_key_set": True,
                "provider_initialized": False,
                "debug_timestamp": datetime.now().isoformat()
            }

    except Exception as e:
        logger.error(f"Debug Deepgram API test error: {e}")
        return {
            "success": False,
            "error": str(e),
            "error_type": type(e).__name__,
            "debug_timestamp": datetime.now().isoformat()
        }


@router.post("/debug/test-openai-transcription")
async def debug_test_openai_transcription():
    """Debug endpoint to test OpenAI transcription API connectivity"""
    try:
        from app.providers.openai_provider import OpenAIProvider
        from app.config.provider_config import provider_config
        import asyncio

        if not provider_config.openai_api_key:
            return {
                "success": False,
                "error": "OpenAI API key not configured",
                "api_key_set": False
            }

        # Test provider initialization
        try:
            provider = OpenAIProvider(
                api_key=provider_config.openai_api_key,
                model_config={
                    'whisper_model': provider_config.openai_whisper_model,
                    'chat_model': provider_config.openai_chat_model,
                    'timeout': 30
                }
            )

            # Test health check
            health_result = await provider.health_check()

            return {
                "success": True,
                "api_key_set": True,
                "provider_initialized": True,
                "health_check": health_result,
                "config": {
                    "whisper_model": provider.model_config['whisper_model'],
                    "chat_model": provider.model_config['chat_model']
                },
                "debug_timestamp": datetime.now().isoformat()
            }

        except Exception as provider_error:
            return {
                "success": False,
                "error": str(provider_error),
                "error_type": type(provider_error).__name__,
                "api_key_set": True,
                "provider_initialized": False,
                "debug_timestamp": datetime.now().isoformat()
            }

    except Exception as e:
        logger.error(f"Debug OpenAI API test error: {e}")
        return {
            "success": False,
            "error": str(e),
            "error_type": type(e).__name__,
            "debug_timestamp": datetime.now().isoformat()
        }


@router.get("/debug/provider-config")
async def debug_provider_config():
    """Debug endpoint to check provider configuration"""
    try:
        from app.config.provider_config import provider_config

        # Safely expose configuration without API keys
        config_debug = {
            "transcription_provider": provider_config.transcription_provider.value,
            "llm_provider": provider_config.llm_provider.value,
            "api_keys_configured": {
                "openai": bool(provider_config.openai_api_key),
                "novita": bool(provider_config.novita_api_key),
                "anthropic": bool(provider_config.anthropic_api_key)
            },
            "models": {
                "novita_whisper": provider_config.novita_whisper_model,
                "novita_llm": provider_config.novita_llm_model,
                "openai_whisper": provider_config.openai_whisper_model,
                "openai_chat": provider_config.openai_chat_model
            },
            "timeouts": {
                "api_timeout": provider_config.api_timeout_seconds,
                "transcription_timeout": provider_config.transcription_timeout_seconds,
                "analysis_timeout": provider_config.analysis_timeout_seconds
            },
            "rate_limiting": {
                "enabled": provider_config.enable_rate_limiting,
                "transcription_rate": provider_config.transcription_rate_limit,
                "analysis_rate": provider_config.analysis_rate_limit
            },
            "file_constraints": {
                "max_size_mb": provider_config.max_file_size_mb,
                "max_duration_minutes": provider_config.max_audio_duration_minutes,
                "allowed_extensions": provider_config.get_allowed_extensions()
            }
        }

        return {
            "success": True,
            "configuration": config_debug,
            "debug_timestamp": datetime.now().isoformat()
        }

    except Exception as e:
        logger.error(f"Debug provider config error: {e}")
        return {
            "success": False,
            "error": str(e),
            "error_type": type(e).__name__,
            "debug_timestamp": datetime.now().isoformat()
        }


@router.post("/debug/satisfaction-flow")
async def debug_satisfaction_flow(
    customer_id: str = Query(..., description="Customer ID to process"),
    use_cached_transcriptions: bool = Query(False, description="Use existing transcriptions if available")
):
    """Debug endpoint to test the complete satisfaction analysis flow"""
    try:
        from pathlib import Path
        from app.tools.crewai_tools import transcribe_audio, analyze_satisfaction
        from app.services.file_service import file_service
        import glob
        import json
        import asyncio

        logger.info(f"Debug satisfaction flow called for customer: {customer_id}")

        # Step 1: Find all recordings for the customer
        recordings_dir = Path("/var/projects/radicle/voiceagent/data/recordings")
        if not recordings_dir.exists():
            return {
                "success": False,
                "error": "Recordings directory not found",
                "recordings_dir": str(recordings_dir)
            }

        # Find recordings matching customer pattern: {customer_id}_q*_*.wav
        recording_pattern = f"{customer_id}_q*_*.wav"
        recording_files = list(recordings_dir.glob(recording_pattern))

        if not recording_files:
            # Try broader pattern
            recording_pattern = f"{customer_id}_*.wav"
            recording_files = list(recordings_dir.glob(recording_pattern))

        if not recording_files:
            return {
                "success": False,
                "error": f"No recordings found for customer {customer_id}",
                "search_pattern": recording_pattern,
                "recordings_dir": str(recordings_dir)
            }

        logger.info(f"Found {len(recording_files)} recordings for customer {customer_id}")

        # Step 2: Get customer data for questions
        try:
            customer = await file_service.get_customer_by_id(customer_id)
            if not customer:
                return {
                    "success": False,
                    "error": f"Customer {customer_id} not found in customer database"
                }
            questions = customer.questions if hasattr(customer, 'questions') else ["General satisfaction question"]
        except Exception as e:
            logger.warning(f"Could not load customer data: {e}, using default questions")
            questions = ["How satisfied are you with our service?", "Would you recommend us to others?"]

        # Step 3: Process transcriptions
        transcription_results = []
        all_transcription_text = ""

        for recording_file in recording_files:
            try:
                logger.info(f"Processing transcription for: {recording_file.name}")

                # Check for cached transcription if requested
                transcription_cache_dir = Path("/var/projects/radicle/voiceagent/data/transcriptions") / customer_id
                transcription_cache_file = transcription_cache_dir / f"{recording_file.stem}.json"

                cached_transcription = None
                cached_data = None
                if transcription_cache_file.exists():
                    try:
                        with open(transcription_cache_file, 'r', encoding='utf-8') as f:
                            cached_data = json.load(f)
                            cached_transcription = cached_data.get('text', '')
                            logger.info(f"Using cached transcription for {recording_file.name}")
                    except Exception as e:
                        logger.warning(f"Could not read cached transcription: {e}")
                        cached_data = None

                if cached_transcription and cached_data:
                    transcription_result = {
                        "success": True,
                        "text": cached_transcription,
                        "confidence": cached_data.get("confidence"),
                        "language": cached_data.get("language"),
                        "duration": cached_data.get("duration"),
                        "provider": cached_data.get("provider"),
                        "timestamp": cached_data.get("timestamp"),
                        "segments": cached_data.get("segments"),
                        "source": "cached",
                        "file": recording_file.name,
                        "cached_at": cached_data.get("cached_at"),
                        "cache_file": str(transcription_cache_file)
                    }
                #else:
                    # Perform new transcription
                    
                    # Cache the transcription result if successful
                   
                transcription_results.append(transcription_result)

                if transcription_result.get("success") and transcription_result.get("text"):
                    all_transcription_text += f"\n[File: {recording_file.name}]\n{transcription_result['text']}\n"

            except Exception as e:
                logger.error(f"Error processing transcription for {recording_file.name}: {e}")
                transcription_results.append({
                    "success": False,
                    "error": str(e),
                    "file": recording_file.name,
                    "source": "error"
                })

        if not all_transcription_text.strip():
            return {
                "success": False,
                "error": "No successful transcriptions obtained",
                "transcription_results": transcription_results,
                "recordings_processed": len(recording_files)
            }

        # Step 4: Perform satisfaction analysis
        try:
            logger.info(f"Starting satisfaction analysis for customer {customer_id}")

            analysis_result = analyze_satisfaction.func(all_transcription_text, questions)

            # Calculate cache usage statistics
            cached_count = len([r for r in transcription_results if r.get("source") == "cached"])
            api_count = len([r for r in transcription_results if r.get("source") == "api"])
            error_count = len([r for r in transcription_results if not r.get("success")])

            # Prepare the complete result
            result = {
                "success": True,
                "customer_id": customer_id,
                "recordings_found": len(recording_files),
                "recordings_processed": len([r for r in transcription_results if r.get("success")]),
                "cache_usage": {
                    "cached_transcriptions": cached_count,
                    "new_api_calls": api_count,
                    "failed_transcriptions": error_count,
                    "cache_hit_rate": f"{(cached_count / len(recording_files) * 100):.1f}%" if recording_files else "0%"
                },
                "recording_files": [f.name for f in recording_files],
                "transcription_results": transcription_results,
                "combined_transcription": all_transcription_text,
                "questions_used": questions,
                "satisfaction_analysis": analysis_result,
                "processing_timestamp": datetime.now().isoformat()
            }

            # Save analysis result if successful
            if analysis_result.get("success"):
                try:
                    analysis_dir = Path("/var/projects/radicle/voiceagent/data/analysis") / customer_id
                    analysis_dir.mkdir(parents=True, exist_ok=True)

                    analysis_file = analysis_dir / f"debug_analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
                    with open(analysis_file, 'w', encoding='utf-8') as f:
                        json.dump(result, f, indent=2, default=str)

                    result["analysis_saved_to"] = str(analysis_file)
                    logger.info(f"Analysis result saved to: {analysis_file}")
                except Exception as e:
                    logger.warning(f"Could not save analysis result: {e}")

            return result

        except Exception as e:
            logger.error(f"Error in satisfaction analysis: {e}")
            return {
                "success": False,
                "error": f"Satisfaction analysis failed: {str(e)}",
                "customer_id": customer_id,
                "recordings_found": len(recording_files),
                "transcription_results": transcription_results,
                "combined_transcription": all_transcription_text,
                "questions_used": questions,
                "processing_timestamp": datetime.now().isoformat()
            }

    except Exception as e:
        logger.error(f"Debug satisfaction flow error: {e}")
        return {
            "success": False,
            "error": str(e),
            "error_type": type(e).__name__,
            "debug_timestamp": datetime.now().isoformat()
        }


@router.get("/debug/transcription-cache")
async def debug_transcription_cache(
    customer_id: Optional[str] = Query(None, description="Customer ID to check cache for"),
    action: str = Query("status", description="Action: status, clear, or list")
):
    """Debug endpoint to manage transcription cache"""
    try:
        from pathlib import Path
        import json

        cache_base_dir = Path("/var/projects/radicle/voiceagent/data/transcriptions")

        if action == "status":
            # Show overall cache status
            if not cache_base_dir.exists():
                return {
                    "success": True,
                    "cache_status": "empty",
                    "cache_directory": str(cache_base_dir),
                    "total_customers": 0,
                    "total_cached_files": 0
                }

            customers = [d for d in cache_base_dir.iterdir() if d.is_dir()]
            total_files = 0
            customer_stats = {}

            for customer_dir in customers:
                cache_files = list(customer_dir.glob("*.json"))
                total_files += len(cache_files)
                customer_stats[customer_dir.name] = {
                    "cached_files": len(cache_files),
                    "files": [f.name for f in cache_files]
                }

            return {
                "success": True,
                "cache_status": "active",
                "cache_directory": str(cache_base_dir),
                "total_customers": len(customers),
                "total_cached_files": total_files,
                "customer_cache_stats": customer_stats,
                "debug_timestamp": datetime.now().isoformat()
            }

        elif action == "clear":
            # Clear cache for specific customer or all
            if customer_id:
                customer_cache_dir = cache_base_dir / customer_id
                if customer_cache_dir.exists():
                    import shutil
                    shutil.rmtree(customer_cache_dir)
                    return {
                        "success": True,
                        "action": "cleared",
                        "target": f"customer {customer_id}",
                        "cache_directory": str(customer_cache_dir)
                    }
                else:
                    return {
                        "success": False,
                        "error": f"No cache found for customer {customer_id}",
                        "cache_directory": str(customer_cache_dir)
                    }
            else:
                # Clear all cache
                if cache_base_dir.exists():
                    import shutil
                    shutil.rmtree(cache_base_dir)
                    cache_base_dir.mkdir(parents=True, exist_ok=True)
                return {
                    "success": True,
                    "action": "cleared",
                    "target": "all customers",
                    "cache_directory": str(cache_base_dir)
                }

        elif action == "list":
            # List cached files for specific customer
            if not customer_id:
                return {
                    "success": False,
                    "error": "Customer ID required for list action"
                }

            customer_cache_dir = cache_base_dir / customer_id
            if not customer_cache_dir.exists():
                return {
                    "success": True,
                    "customer_id": customer_id,
                    "cached_files": [],
                    "cache_directory": str(customer_cache_dir)
                }

            cached_files = []
            for cache_file in customer_cache_dir.glob("*.json"):
                try:
                    with open(cache_file, 'r', encoding='utf-8') as f:
                        cache_data = json.load(f)
                    cached_files.append({
                        "file_name": cache_file.name,
                        "original_audio": cache_data.get("file_name"),
                        "text_preview": cache_data.get("text", "")[:100] + "..." if len(cache_data.get("text", "")) > 100 else cache_data.get("text", ""),
                        "language": cache_data.get("language"),
                        "confidence": cache_data.get("confidence"),
                        "duration": cache_data.get("duration"),
                        "cached_at": cache_data.get("cached_at"),
                        "provider": cache_data.get("provider")
                    })
                except Exception as e:
                    cached_files.append({
                        "file_name": cache_file.name,
                        "error": f"Failed to read cache file: {e}"
                    })

            return {
                "success": True,
                "customer_id": customer_id,
                "cached_files": cached_files,
                "total_cached": len(cached_files),
                "cache_directory": str(customer_cache_dir),
                "debug_timestamp": datetime.now().isoformat()
            }

        else:
            return {
                "success": False,
                "error": f"Invalid action: {action}. Supported actions: status, clear, list"
            }

    except Exception as e:
        logger.error(f"Debug transcription cache error: {e}")
        return {
            "success": False,
            "error": str(e),
            "error_type": type(e).__name__,
            "debug_timestamp": datetime.now().isoformat()
        }


@router.post("/debug/test-novita-analysis")
async def debug_test_novita_analysis():
    """Debug endpoint to test Novita analysis API connectivity"""
    try:
        from app.providers.novita_provider import NovitaProvider
        from app.config.provider_config import provider_config

        if not provider_config.novita_api_key:
            return {
                "success": False,
                "error": "Novita API key not configured",
                "api_key_set": False
            }

        # Test provider initialization
        try:
            analysis_config = provider_config.get_analysis_config()
            provider = NovitaProvider(
                api_key=analysis_config['api_key'],
                model_config=analysis_config['model_config']
            )

            # Test health check first
            health_result = await provider.health_check()

            # Test simple analysis
            test_text = "I am very satisfied with the service. Great experience!"
            test_questions = ["How satisfied are you with our service?"]

            try:
                analysis_result = await provider.analyze_sentiment(test_text, test_questions)
                await provider.client.aclose()

                return {
                    "success": True,
                    "api_key_set": True,
                    "provider_initialized": True,
                    "health_check": health_result,
                    "test_analysis": {
                        "input_text": test_text,
                        "input_questions": test_questions,
                        "result": {
                            "success": True,
                            "satisfaction_score": analysis_result.satisfaction_score,
                            "sentiment": analysis_result.sentiment,
                            "confidence": analysis_result.confidence,
                            "provider": analysis_result.provider
                        }
                    },
                    "config": {
                        "chat_model": analysis_config['model_config']['chat_model'],
                        "max_tokens": analysis_config['model_config']['max_tokens'],
                        "temperature": analysis_config['model_config']['temperature']
                    },
                    "debug_timestamp": datetime.now().isoformat()
                }

            except Exception as analysis_error:
                await provider.client.aclose()
                return {
                    "success": False,
                    "error": str(analysis_error),
                    "error_type": type(analysis_error).__name__,
                    "api_key_set": True,
                    "provider_initialized": True,
                    "health_check": health_result,
                    "config": {
                        "chat_model": analysis_config['model_config']['chat_model'],
                        "max_tokens": analysis_config['model_config']['max_tokens'],
                        "temperature": analysis_config['model_config']['temperature']
                    },
                    "debug_timestamp": datetime.now().isoformat()
                }

        except Exception as provider_error:
            return {
                "success": False,
                "error": str(provider_error),
                "error_type": type(provider_error).__name__,
                "api_key_set": True,
                "provider_initialized": False,
                "debug_timestamp": datetime.now().isoformat()
            }

    except Exception as e:
        logger.error(f"Debug Novita analysis test error: {e}")
        return {
            "success": False,
            "error": str(e),
            "error_type": type(e).__name__,
            "debug_timestamp": datetime.now().isoformat()
        }


@router.get("/debug/environment")
async def debug_environment():
    """Debug endpoint to check environment variables and setup"""
    try:
        import os

        # Check key environment variables (without exposing values)
        env_vars = {
            "TRANSCRIPTION_PROVIDER": os.getenv("TRANSCRIPTION_PROVIDER"),
            "LLM_PROVIDER": os.getenv("LLM_PROVIDER"),
            "NOVITA_API_KEY_SET": bool(os.getenv("NOVITA_API_KEY")),
            "OPENAI_API_KEY_SET": bool(os.getenv("OPENAI_API_KEY")),
            "ANTHROPIC_API_KEY_SET": bool(os.getenv("ANTHROPIC_API_KEY")),
            "ENABLE_RATE_LIMITING": os.getenv("ENABLE_RATE_LIMITING"),
            "MAX_FILE_SIZE_MB": os.getenv("MAX_FILE_SIZE_MB"),
            "API_TIMEOUT_SECONDS": os.getenv("API_TIMEOUT_SECONDS")
        }

        # Check if .env file exists
        from pathlib import Path
        env_file_path = Path("/var/projects/radicle/voiceagent/.env")
        env_file_exists = env_file_path.exists()

        # Check data directories
        data_dirs = {
            "base_data": Path("/var/projects/radicle/voiceagent/data").exists(),
            "recordings": Path("/var/projects/radicle/voiceagent/data/recordings").exists(),
            "transcriptions": Path("/var/projects/radicle/voiceagent/data/transcriptions").exists(),
            "analysis": Path("/var/projects/radicle/voiceagent/data/analysis").exists()
        }

        return {
            "success": True,
            "environment_variables": env_vars,
            "env_file_exists": env_file_exists,
            "data_directories": data_dirs,
            "python_path": os.getenv("PYTHONPATH"),
            "debug_timestamp": datetime.now().isoformat()
        }

    except Exception as e:
        logger.error(f"Debug environment error: {e}")
        return {
            "success": False,
            "error": str(e),
            "error_type": type(e).__name__,
            "debug_timestamp": datetime.now().isoformat()
        }


# Language Support Endpoints
@router.get("/language/info")
async def get_language_info(language: Optional[str] = Query(None, description="Language code (e.g., 'hi', 'en')")):
    """Get language support information"""
    try:
        info = LanguageSupport.get_language_info(language)
        return {
            "language_support": info,
            "supported_languages": LanguageSupport.get_supported_languages(),
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        logger.error(f"Error getting language info: {e}")
        raise HTTPException(status_code=500, detail="Error getting language information")


@router.get("/language/test-templates")
async def test_language_templates(language: Optional[str] = Query(None, description="Language code to test")):
    """Test language templates with sample data"""
    try:
        test_data = {
            "name": "राम शर्मा" if language == "hi" else "John Doe",
            "question_count": 3,
            "question_number": 1,
            "total_questions": 3,
            "question": "क्या आप हमारी सेवा से संतुष्ट हैं?" if language == "hi" else "Are you satisfied with our service?"
        }
        
        templates = {}
        for key in ["greeting", "question_intro", "completion", "error", "technical_issue"]:
            try:
                if key == "greeting":
                    templates[key] = LanguageSupport.get_text(key, language, **test_data)
                elif key == "question_intro":
                    templates[key] = LanguageSupport.get_text(key, language, **test_data)
                elif key == "completion":
                    templates[key] = LanguageSupport.get_text(key, language, name=test_data["name"])
                else:
                    templates[key] = LanguageSupport.get_text(key, language)
            except Exception as e:
                templates[key] = f"Error: {str(e)}"
        
        return {
            "test_language": language or "default",
            "voice_config": LanguageSupport.get_voice(language),
            "test_templates": templates,
            "test_data_used": test_data,
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        logger.error(f"Error testing language templates: {e}")
        raise HTTPException(status_code=500, detail="Error testing language templates")