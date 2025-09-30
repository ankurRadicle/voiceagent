import httpx
import speech_recognition as sr
from pathlib import Path
from typing import Optional, Dict, Any, List
import logging
import asyncio
import tempfile
from pydub import AudioSegment
from app.config.settings import settings

logger = logging.getLogger(__name__)


class TranscriptionService:
    def __init__(self):
        self.recognizer = sr.Recognizer()
        
        # Configure recognition settings for better accuracy
        self.recognizer.energy_threshold = 300
        self.recognizer.dynamic_energy_threshold = True
        self.recognizer.pause_threshold = 0.8
        self.recognizer.phrase_threshold = 0.3
        self.recognizer.non_speaking_duration = 0.8

    async def transcribe_audio(self, audio_file: Path, 
                             engine: str = "google") -> Dict[str, Any]:
        """Transcribe audio file to text using specified engine"""
        try:
            # Convert audio to WAV format if needed
            wav_file = await self._prepare_audio_for_transcription(audio_file)
            
            if not wav_file:
                return {
                    "success": False,
                    "error": "Failed to prepare audio for transcription",
                    "transcript": None
                }
            
            # Perform transcription based on engine
            if engine == "google":
                result = await self._transcribe_with_google(wav_file)
            elif engine == "whisper":
                result = await self._transcribe_with_whisper(wav_file)
            elif engine == "azure":
                result = await self._transcribe_with_azure(wav_file)
            else:
                result = {
                    "success": False,
                    "error": f"Unsupported transcription engine: {engine}",
                    "transcript": None
                }
            
            # Clean up temporary file if created
            if wav_file != audio_file and wav_file.exists():
                wav_file.unlink()
            
            # Add metadata to result
            result["audio_file"] = str(audio_file)
            result["engine_used"] = engine
            result["file_size_bytes"] = audio_file.stat().st_size
            
            return result
            
        except Exception as e:
            logger.error(f"Error transcribing audio {audio_file}: {e}")
            return {
                "success": False,
                "error": str(e),
                "transcript": None,
                "audio_file": str(audio_file)
            }

    async def _prepare_audio_for_transcription(self, audio_file: Path) -> Optional[Path]:
        """Convert audio to WAV format suitable for transcription"""
        try:
            # If already WAV, check if it needs conversion
            if audio_file.suffix.lower() == '.wav':
                audio = AudioSegment.from_wav(str(audio_file))
            else:
                audio = AudioSegment.from_file(str(audio_file))
            
            # Convert to mono, 16kHz, 16-bit for best transcription results
            audio = audio.set_channels(1)
            audio = audio.set_frame_rate(16000)
            audio = audio.set_sample_width(2)  # 16-bit
            
            # If original is already in correct format, return it
            if (audio_file.suffix.lower() == '.wav' and 
                audio.frame_rate == 16000 and 
                audio.channels == 1 and 
                audio.sample_width == 2):
                return audio_file
            
            # Create temporary WAV file
            with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as temp_file:
                temp_path = Path(temp_file.name)
                audio.export(str(temp_path), format='wav')
                return temp_path
                
        except Exception as e:
            logger.error(f"Error preparing audio for transcription: {e}")
            return None

    async def _transcribe_with_google(self, audio_file: Path) -> Dict[str, Any]:
        """Transcribe using Google Speech Recognition (free tier)"""
        try:
            with sr.AudioFile(str(audio_file)) as source:
                # Record the audio data
                audio_data = self.recognizer.record(source)
                
                # Perform recognition
                try:
                    transcript = self.recognizer.recognize_google(
                        audio_data, 
                        language='en-US',
                        show_all=False
                    )
                    
                    return {
                        "success": True,
                        "transcript": transcript,
                        "confidence": None,  # Google free API doesn't return confidence
                        "language": "en-US",
                        "error": None
                    }
                    
                except sr.UnknownValueError:
                    return {
                        "success": False,
                        "transcript": None,
                        "error": "Could not understand audio",
                        "confidence": 0.0
                    }
                except sr.RequestError as e:
                    return {
                        "success": False,
                        "transcript": None,
                        "error": f"Google Speech Recognition error: {e}",
                        "confidence": 0.0
                    }
                    
        except Exception as e:
            return {
                "success": False,
                "transcript": None,
                "error": f"Error with Google transcription: {e}",
                "confidence": 0.0
            }

    async def _transcribe_with_whisper(self, audio_file: Path) -> Dict[str, Any]:
        """Transcribe using OpenAI Whisper (requires openai package)"""
        try:
            import openai
            
            # This would require OpenAI API key
            # For now, return a placeholder implementation
            return {
                "success": False,
                "transcript": None,
                "error": "Whisper transcription not yet implemented - requires OpenAI API key",
                "confidence": 0.0
            }
            
        except ImportError:
            return {
                "success": False,
                "transcript": None,
                "error": "OpenAI package not installed. Run: pip install openai",
                "confidence": 0.0
            }
        except Exception as e:
            return {
                "success": False,
                "transcript": None,
                "error": f"Error with Whisper transcription: {e}",
                "confidence": 0.0
            }

    async def _transcribe_with_azure(self, audio_file: Path) -> Dict[str, Any]:
        """Transcribe using Azure Speech Services"""
        try:
            # Placeholder for Azure Speech Services
            # Would require azure-cognitiveservices-speech package and API key
            return {
                "success": False,
                "transcript": None,
                "error": "Azure transcription not yet implemented - requires Azure Speech API key",
                "confidence": 0.0
            }
            
        except Exception as e:
            return {
                "success": False,
                "transcript": None,
                "error": f"Error with Azure transcription: {e}",
                "confidence": 0.0
            }

    async def transcribe_multiple_files(self, audio_files: List[Path], 
                                      engine: str = "google") -> List[Dict[str, Any]]:
        """Transcribe multiple audio files concurrently"""
        try:
            # Create transcription tasks
            tasks = [
                self.transcribe_audio(audio_file, engine) 
                for audio_file in audio_files
            ]
            
            # Execute all transcriptions concurrently
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Process results and handle exceptions
            processed_results = []
            for i, result in enumerate(results):
                if isinstance(result, Exception):
                    processed_results.append({
                        "success": False,
                        "error": str(result),
                        "transcript": None,
                        "audio_file": str(audio_files[i])
                    })
                else:
                    processed_results.append(result)
            
            return processed_results
            
        except Exception as e:
            logger.error(f"Error transcribing multiple files: {e}")
            return [
                {
                    "success": False,
                    "error": str(e),
                    "transcript": None,
                    "audio_file": str(audio_file)
                }
                for audio_file in audio_files
            ]

    async def analyze_transcript(self, transcript: str) -> Dict[str, Any]:
        """Analyze transcript for sentiment, keywords, and other insights"""
        try:
            if not transcript or not transcript.strip():
                return {
                    "word_count": 0,
                    "character_count": 0,
                    "sentences": [],
                    "keywords": [],
                    "sentiment": "neutral",
                    "confidence_indicators": [],
                    "question_indicators": []
                }
            
            # Basic text analysis
            words = transcript.split()
            sentences = [s.strip() for s in transcript.split('.') if s.strip()]
            
            # Extract potential keywords (words longer than 4 characters, excluding common words)
            common_words = {'that', 'this', 'with', 'have', 'will', 'been', 'from', 'they', 'know', 
                           'want', 'been', 'good', 'much', 'some', 'very', 'when', 'come', 'here',
                           'would', 'there', 'could', 'other', 'after', 'first', 'well', 'many'}
            
            keywords = [word.lower().strip('.,!?;:') for word in words 
                       if len(word) > 4 and word.lower() not in common_words]
            keywords = list(set(keywords))[:10]  # Top 10 unique keywords
            
            # Simple sentiment analysis based on keywords
            positive_words = ['good', 'great', 'excellent', 'amazing', 'wonderful', 'fantastic', 
                             'love', 'like', 'satisfied', 'happy', 'pleased', 'yes']
            negative_words = ['bad', 'terrible', 'awful', 'horrible', 'hate', 'dislike', 
                             'unsatisfied', 'unhappy', 'disappointed', 'no', 'never']
            
            transcript_lower = transcript.lower()
            positive_count = sum(1 for word in positive_words if word in transcript_lower)
            negative_count = sum(1 for word in negative_words if word in transcript_lower)
            
            if positive_count > negative_count:
                sentiment = "positive"
            elif negative_count > positive_count:
                sentiment = "negative"
            else:
                sentiment = "neutral"
            
            # Look for confidence indicators
            confidence_indicators = []
            confidence_phrases = ['i think', 'maybe', 'probably', 'definitely', 'certainly', 
                                'absolutely', 'sure', 'positive', 'confident']
            for phrase in confidence_phrases:
                if phrase in transcript_lower:
                    confidence_indicators.append(phrase)
            
            # Look for question indicators
            question_indicators = []
            if '?' in transcript:
                question_indicators.append('contains_questions')
            if any(word in transcript_lower for word in ['what', 'how', 'when', 'where', 'why', 'who']):
                question_indicators.append('contains_question_words')
            
            return {
                "word_count": len(words),
                "character_count": len(transcript),
                "sentences": sentences,
                "keywords": keywords,
                "sentiment": sentiment,
                "positive_indicators": positive_count,
                "negative_indicators": negative_count,
                "confidence_indicators": confidence_indicators,
                "question_indicators": question_indicators,
                "analysis_successful": True
            }
            
        except Exception as e:
            logger.error(f"Error analyzing transcript: {e}")
            return {
                "analysis_successful": False,
                "error": str(e),
                "word_count": 0,
                "sentiment": "unknown"
            }

    async def get_transcription_summary(self, customer_id: str, 
                                      audio_files: List[Path]) -> Dict[str, Any]:
        """Get comprehensive transcription summary for a customer's responses"""
        try:
            # Transcribe all files
            transcription_results = await self.transcribe_multiple_files(audio_files)
            
            # Analyze successful transcriptions
            successful_transcripts = [
                result["transcript"] for result in transcription_results 
                if result["success"] and result["transcript"]
            ]
            
            if not successful_transcripts:
                return {
                    "customer_id": customer_id,
                    "total_files": len(audio_files),
                    "successful_transcriptions": 0,
                    "failed_transcriptions": len(audio_files),
                    "transcripts": [],
                    "overall_analysis": {
                        "total_words": 0,
                        "overall_sentiment": "unknown",
                        "key_themes": []
                    }
                }
            
            # Analyze each transcript
            analyses = []
            for i, transcript in enumerate(successful_transcripts):
                analysis = await self.analyze_transcript(transcript)
                analysis["question_number"] = i + 1
                analysis["transcript"] = transcript
                analyses.append(analysis)
            
            # Overall analysis
            total_words = sum(analysis.get("word_count", 0) for analysis in analyses)
            sentiments = [analysis.get("sentiment", "neutral") for analysis in analyses]
            
            # Determine overall sentiment
            sentiment_counts = {"positive": 0, "negative": 0, "neutral": 0}
            for sentiment in sentiments:
                sentiment_counts[sentiment] = sentiment_counts.get(sentiment, 0) + 1
            
            overall_sentiment = max(sentiment_counts, key=sentiment_counts.get)
            
            # Extract key themes (most common keywords across all responses)
            all_keywords = []
            for analysis in analyses:
                all_keywords.extend(analysis.get("keywords", []))
            
            keyword_counts = {}
            for keyword in all_keywords:
                keyword_counts[keyword] = keyword_counts.get(keyword, 0) + 1
            
            key_themes = sorted(keyword_counts.keys(), key=keyword_counts.get, reverse=True)[:5]
            
            return {
                "customer_id": customer_id,
                "total_files": len(audio_files),
                "successful_transcriptions": len(successful_transcripts),
                "failed_transcriptions": len(audio_files) - len(successful_transcripts),
                "transcripts": analyses,
                "overall_analysis": {
                    "total_words": total_words,
                    "overall_sentiment": overall_sentiment,
                    "sentiment_breakdown": sentiment_counts,
                    "key_themes": key_themes,
                    "response_completeness": len(successful_transcripts) / len(audio_files) * 100
                },
                "transcription_results": transcription_results
            }
            
        except Exception as e:
            logger.error(f"Error creating transcription summary for customer {customer_id}: {e}")
            return {
                "customer_id": customer_id,
                "error": str(e),
                "successful_transcriptions": 0,
                "failed_transcriptions": len(audio_files)
            }


# Global instance
transcription_service = TranscriptionService()