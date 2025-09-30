import httpx
import aiofiles
from pathlib import Path
from typing import Optional, Dict, Any, List, Tuple
import logging
from pydub import AudioSegment
from pydub.effects import normalize
import wave
import io
import asyncio
from app.config.settings import settings

logger = logging.getLogger(__name__)


class AudioService:
    def __init__(self):
        self.recordings_dir = Path(settings.recordings_dir)
        self.audio_format = settings.audio_format
        
        # Ensure recordings directory exists
        self.recordings_dir.mkdir(parents=True, exist_ok=True)

    async def download_recording(self, recording_url: str, filename: str) -> bool:
        """Download recording from Twilio and save to local storage"""
        try:
            file_path = self.recordings_dir / filename
            
            # Add proper extension if not present
            if not file_path.suffix:
                file_path = file_path.with_suffix(f'.{self.audio_format}')
            
            async with httpx.AsyncClient() as client:
                # Twilio requires authentication for downloading recordings
                auth = (settings.twilio_account_sid, settings.twilio_auth_token)
                
                response = await client.get(recording_url, auth=auth)
                response.raise_for_status()
                
                # Save the audio file
                async with aiofiles.open(file_path, 'wb') as f:
                    await f.write(response.content)
                
                logger.info(f"Successfully downloaded recording: {filename}")
                return True
                
        except httpx.HTTPStatusError as e:
            logger.error(f"HTTP error downloading recording {filename}: {e}")
            return False
        except Exception as e:
            logger.error(f"Error downloading recording {filename}: {e}")
            return False

    async def get_recording_info(self, filename: str) -> Optional[Dict[str, Any]]:
        """Get information about a stored recording file"""
        try:
            file_path = self.recordings_dir / filename
            
            if not file_path.exists():
                return None
            
            file_stats = file_path.stat()
            
            return {
                'filename': filename,
                'file_path': str(file_path),
                'size_bytes': file_stats.st_size,
                'size_mb': round(file_stats.st_size / (1024 * 1024), 2),
                'created_at': file_stats.st_ctime,
                'modified_at': file_stats.st_mtime,
                'exists': True
            }
            
        except Exception as e:
            logger.error(f"Error getting recording info for {filename}: {e}")
            return None

    async def delete_recording(self, filename: str) -> bool:
        """Delete a recording file"""
        try:
            file_path = self.recordings_dir / filename
            
            if file_path.exists():
                file_path.unlink()
                logger.info(f"Deleted recording: {filename}")
                return True
            else:
                logger.warning(f"Recording file not found: {filename}")
                return False
                
        except Exception as e:
            logger.error(f"Error deleting recording {filename}: {e}")
            return False

    async def list_recordings(self, customer_id: Optional[str] = None) -> Dict[str, Any]:
        """List all recordings, optionally filtered by customer ID"""
        try:
            recordings = []
            pattern = f"{customer_id}_*" if customer_id else "*"
            
            for file_path in self.recordings_dir.glob(pattern):
                if file_path.is_file():
                    file_stats = file_path.stat()
                    recordings.append({
                        'filename': file_path.name,
                        'size_bytes': file_stats.st_size,
                        'size_mb': round(file_stats.st_size / (1024 * 1024), 2),
                        'created_at': file_stats.st_ctime,
                        'modified_at': file_stats.st_mtime
                    })
            
            # Sort by creation time (newest first)
            recordings.sort(key=lambda x: x['created_at'], reverse=True)
            
            total_size_bytes = sum(r['size_bytes'] for r in recordings)
            
            return {
                'recordings': recordings,
                'count': len(recordings),
                'total_size_bytes': total_size_bytes,
                'total_size_mb': round(total_size_bytes / (1024 * 1024), 2),
                'customer_filter': customer_id
            }
            
        except Exception as e:
            logger.error(f"Error listing recordings: {e}")
            return {
                'recordings': [],
                'count': 0,
                'total_size_bytes': 0,
                'total_size_mb': 0.0,
                'error': str(e)
            }

    async def cleanup_old_recordings(self, days_old: int = 30) -> Dict[str, Any]:
        """Clean up recordings older than specified days"""
        try:
            import time
            
            current_time = time.time()
            cutoff_time = current_time - (days_old * 24 * 60 * 60)  # Convert days to seconds
            
            deleted_files = []
            total_size_freed = 0
            
            for file_path in self.recordings_dir.glob("*"):
                if file_path.is_file():
                    file_stats = file_path.stat()
                    
                    if file_stats.st_mtime < cutoff_time:
                        file_size = file_stats.st_size
                        file_path.unlink()
                        
                        deleted_files.append({
                            'filename': file_path.name,
                            'size_bytes': file_size,
                            'age_days': round((current_time - file_stats.st_mtime) / (24 * 60 * 60), 1)
                        })
                        total_size_freed += file_size
            
            logger.info(f"Cleanup completed: {len(deleted_files)} files deleted, "
                       f"{round(total_size_freed / (1024 * 1024), 2)} MB freed")
            
            return {
                'success': True,
                'deleted_files': deleted_files,
                'files_deleted': len(deleted_files),
                'size_freed_bytes': total_size_freed,
                'size_freed_mb': round(total_size_freed / (1024 * 1024), 2),
                'cutoff_days': days_old
            }
            
        except Exception as e:
            logger.error(f"Error during cleanup: {e}")
            return {
                'success': False,
                'error': str(e),
                'files_deleted': 0,
                'size_freed_bytes': 0
            }

    def get_storage_stats(self) -> Dict[str, Any]:
        """Get storage statistics for recordings directory"""
        try:
            total_size = 0
            file_count = 0
            
            for file_path in self.recordings_dir.glob("*"):
                if file_path.is_file():
                    file_count += 1
                    total_size += file_path.stat().st_size
            
            # Get available disk space
            disk_usage = self.recordings_dir.stat()
            
            return {
                'recordings_count': file_count,
                'total_size_bytes': total_size,
                'total_size_mb': round(total_size / (1024 * 1024), 2),
                'total_size_gb': round(total_size / (1024 * 1024 * 1024), 2),
                'recordings_directory': str(self.recordings_dir),
                'directory_exists': self.recordings_dir.exists()
            }
            
        except Exception as e:
            logger.error(f"Error getting storage stats: {e}")
            return {
                'error': str(e),
                'recordings_count': 0,
                'total_size_bytes': 0
            }

    async def validate_recording_url(self, recording_url: str) -> bool:
        """Validate that a recording URL is accessible"""
        try:
            async with httpx.AsyncClient() as client:
                auth = (settings.twilio_account_sid, settings.twilio_auth_token)
                
                # Just check headers, don't download the full file
                response = await client.head(recording_url, auth=auth)
                return response.status_code == 200
                
        except Exception as e:
            logger.error(f"Error validating recording URL: {e}")
            return False

    def generate_filename(self, customer_id: str, question_index: int, 
                         recording_sid: str, extension: Optional[str] = None) -> str:
        """Generate a standardized filename for recordings"""
        if extension is None:
            extension = self.audio_format
        
        # Remove any dots from the extension
        extension = extension.lstrip('.')
        
        # Format: customerID_questionIndex_recordingSID.extension
        return f"{customer_id}_q{question_index}_{recording_sid}.{extension}"

    async def convert_audio_format(self, input_file: Path, output_format: str = "wav",
                                 sample_rate: int = 16000, channels: int = 1) -> Optional[Path]:
        """Convert audio file to specified format with quality optimization"""
        try:
            output_file = input_file.with_suffix(f'.{output_format}')
            
            # Load audio file
            audio = AudioSegment.from_file(str(input_file))
            
            # Convert to mono if specified
            if channels == 1:
                audio = audio.set_channels(1)
            
            # Set sample rate
            audio = audio.set_frame_rate(sample_rate)
            
            # Normalize audio levels
            audio = normalize(audio)
            
            # Export to new format
            audio.export(str(output_file), format=output_format)
            
            logger.info(f"Converted audio: {input_file.name} → {output_file.name}")
            return output_file
            
        except Exception as e:
            logger.error(f"Error converting audio format: {e}")
            return None

    async def validate_audio_quality(self, file_path: Path) -> Dict[str, Any]:
        """Validate audio quality and return metrics"""
        try:
            audio = AudioSegment.from_file(str(file_path))
            
            # Calculate basic metrics
            duration_seconds = len(audio) / 1000.0
            sample_rate = audio.frame_rate
            channels = audio.channels
            bit_depth = audio.sample_width * 8
            
            # Calculate RMS (volume level)
            rms = audio.rms
            
            # Calculate dynamic range
            max_amplitude = audio.max
            dynamic_range = max_amplitude - rms if max_amplitude > 0 else 0
            
            # Quality assessment
            quality_score = self._calculate_quality_score(
                duration_seconds, sample_rate, rms, dynamic_range
            )
            
            return {
                "valid": True,
                "duration_seconds": round(duration_seconds, 2),
                "sample_rate": sample_rate,
                "channels": channels,
                "bit_depth": bit_depth,
                "rms_level": rms,
                "dynamic_range": dynamic_range,
                "quality_score": quality_score,
                "quality_rating": self._get_quality_rating(quality_score),
                "file_size_bytes": file_path.stat().st_size,
                "recommendations": self._get_quality_recommendations(quality_score, rms)
            }
            
        except Exception as e:
            logger.error(f"Error validating audio quality: {e}")
            return {
                "valid": False,
                "error": str(e),
                "quality_score": 0,
                "quality_rating": "invalid"
            }

    def _calculate_quality_score(self, duration: float, sample_rate: int, 
                               rms: float, dynamic_range: float) -> float:
        """Calculate overall quality score (0-100)"""
        score = 100
        
        # Duration scoring (prefer 3-60 seconds)
        if duration < 1:
            score -= 30  # Too short
        elif duration < 3:
            score -= 10  # Short but acceptable
        elif duration > 120:
            score -= 20  # Too long
        
        # Sample rate scoring
        if sample_rate < 8000:
            score -= 40  # Poor quality
        elif sample_rate < 16000:
            score -= 10  # Acceptable
        # 16000+ is good
        
        # Volume level scoring
        if rms < 100:
            score -= 30  # Too quiet
        elif rms > 8000:
            score -= 20  # Too loud
        
        # Dynamic range scoring
        if dynamic_range < 500:
            score -= 15  # Low dynamic range
        
        return max(0, min(100, score))

    def _get_quality_rating(self, score: float) -> str:
        """Get quality rating from score"""
        if score >= 90:
            return "excellent"
        elif score >= 75:
            return "good"
        elif score >= 60:
            return "fair"
        elif score >= 40:
            return "poor"
        else:
            return "unacceptable"

    def _get_quality_recommendations(self, score: float, rms: float) -> List[str]:
        """Get recommendations to improve audio quality"""
        recommendations = []
        
        if score < 60:
            recommendations.append("Consider re-recording with better audio conditions")
        
        if rms < 100:
            recommendations.append("Audio level too low - increase microphone gain")
        elif rms > 8000:
            recommendations.append("Audio level too high - reduce microphone gain")
        
        if score < 75:
            recommendations.append("Ensure quiet environment during recording")
            recommendations.append("Use a quality microphone if possible")
        
        return recommendations

    async def enhance_audio(self, input_file: Path, output_file: Optional[Path] = None) -> Optional[Path]:
        """Enhance audio quality with noise reduction and normalization"""
        try:
            if output_file is None:
                output_file = input_file.with_name(f"enhanced_{input_file.name}")
            
            # Load audio
            audio = AudioSegment.from_file(str(input_file))
            
            # Apply enhancements
            # 1. Normalize volume
            audio = normalize(audio)
            
            # 2. Apply high-pass filter to reduce low-frequency noise
            audio = audio.high_pass_filter(80)
            
            # 3. Apply low-pass filter to reduce high-frequency noise
            audio = audio.low_pass_filter(8000)
            
            # 4. Compress dynamic range slightly
            audio = audio.compress_dynamic_range(threshold=-20.0, ratio=2.0)
            
            # Save enhanced audio
            audio.export(str(output_file), format=self.audio_format)
            
            logger.info(f"Enhanced audio: {input_file.name} → {output_file.name}")
            return output_file
            
        except Exception as e:
            logger.error(f"Error enhancing audio: {e}")
            return None

    async def extract_audio_features(self, file_path: Path) -> Dict[str, Any]:
        """Extract advanced audio features for analysis"""
        try:
            audio = AudioSegment.from_file(str(file_path))
            
            # Basic properties
            duration = len(audio) / 1000.0
            sample_rate = audio.frame_rate
            
            # Split into chunks for analysis
            chunk_size = 1000  # 1 second chunks
            chunks = [audio[i:i+chunk_size] for i in range(0, len(audio), chunk_size)]
            
            # Analyze each chunk
            chunk_volumes = [chunk.rms for chunk in chunks]
            chunk_peaks = [chunk.max for chunk in chunks]
            
            # Calculate features
            features = {
                "duration_seconds": round(duration, 2),
                "sample_rate": sample_rate,
                "channels": audio.channels,
                "bit_depth": audio.sample_width * 8,
                "average_volume": sum(chunk_volumes) / len(chunk_volumes) if chunk_volumes else 0,
                "max_volume": max(chunk_volumes) if chunk_volumes else 0,
                "min_volume": min(chunk_volumes) if chunk_volumes else 0,
                "volume_variance": self._calculate_variance(chunk_volumes),
                "peak_amplitude": max(chunk_peaks) if chunk_peaks else 0,
                "silence_ratio": self._calculate_silence_ratio(chunks),
                "speech_segments": self._detect_speech_segments(chunks),
                "total_chunks": len(chunks)
            }
            
            return features
            
        except Exception as e:
            logger.error(f"Error extracting audio features: {e}")
            return {"error": str(e)}

    def _calculate_variance(self, values: List[float]) -> float:
        """Calculate variance of a list of values"""
        if not values:
            return 0
        mean = sum(values) / len(values)
        return sum((x - mean) ** 2 for x in values) / len(values)

    def _calculate_silence_ratio(self, chunks: List[AudioSegment], 
                               silence_threshold: float = 200) -> float:
        """Calculate the ratio of silence in the audio"""
        if not chunks:
            return 1.0
        
        silent_chunks = sum(1 for chunk in chunks if chunk.rms < silence_threshold)
        return silent_chunks / len(chunks)

    def _detect_speech_segments(self, chunks: List[AudioSegment], 
                              speech_threshold: float = 500) -> List[Dict[str, float]]:
        """Detect speech segments in the audio"""
        segments = []
        in_speech = False
        segment_start = 0
        
        for i, chunk in enumerate(chunks):
            is_speech = chunk.rms > speech_threshold
            
            if is_speech and not in_speech:
                # Start of speech segment
                in_speech = True
                segment_start = i
            elif not is_speech and in_speech:
                # End of speech segment
                in_speech = False
                segments.append({
                    "start_second": segment_start,
                    "end_second": i,
                    "duration": i - segment_start
                })
        
        # Handle case where audio ends during speech
        if in_speech:
            segments.append({
                "start_second": segment_start,
                "end_second": len(chunks),
                "duration": len(chunks) - segment_start
            })
        
        return segments

    async def process_twilio_recording(self, customer_id: str, question_index: int, 
                                     recording_url: str, recording_sid: str) -> Optional[Dict[str, Any]]:
        """Process a recording from Twilio webhook with enhanced capabilities"""
        try:
            # Generate filename
            filename = self.generate_filename(customer_id, question_index, recording_sid)
            
            # Download and save the recording
            success = await self.download_recording(recording_url, filename)
            
            if not success:
                logger.error(f"Failed to download Twilio recording for customer {customer_id}")
                return None
            
            file_path = self.recordings_dir / filename
            
            # Validate audio quality
            quality_metrics = await self.validate_audio_quality(file_path)
            
            # Extract audio features
            audio_features = await self.extract_audio_features(file_path)
            
            # Convert to standard format if needed
            converted_file = None
            if not filename.endswith('.wav'):
                converted_file = await self.convert_audio_format(file_path, 'wav')
            
            # Enhance audio if quality is poor
            enhanced_file = None
            if quality_metrics.get("quality_score", 0) < 70:
                enhanced_file = await self.enhance_audio(file_path)
            
            processing_result = {
                "filename": filename,
                "file_path": str(file_path),
                "quality_metrics": quality_metrics,
                "audio_features": audio_features,
                "converted_file": str(converted_file) if converted_file else None,
                "enhanced_file": str(enhanced_file) if enhanced_file else None,
                "processing_successful": True,
                "recommendations": quality_metrics.get("recommendations", [])
            }
            
            logger.info(f"Successfully processed Twilio recording: {filename} "
                       f"(Quality: {quality_metrics.get('quality_rating', 'unknown')})")
            
            return processing_result
                
        except Exception as e:
            logger.error(f"Error processing Twilio recording: {e}")
            return {
                "filename": None,
                "processing_successful": False,
                "error": str(e)
            }


# Global instance
audio_service = AudioService()