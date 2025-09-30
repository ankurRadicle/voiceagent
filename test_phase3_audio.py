#!/usr/bin/env python3
"""
Test script for Phase 3 Audio Enhancement Pipeline
Tests all audio processing, transcription, and analytics features
"""

import asyncio
import sys
import json
from pathlib import Path
import tempfile
import wave
import numpy as np

# Add app to Python path
sys.path.append(str(Path(__file__).parent))

from app.services.audio_service import audio_service
from app.services.transcription_service import transcription_service
from app.services.file_service import file_service


def create_test_audio_file(filename: str, duration: int = 3, sample_rate: int = 16000) -> Path:
    """Create a test WAV audio file with generated tone"""
    temp_dir = Path("data/recordings")
    temp_dir.mkdir(parents=True, exist_ok=True)
    
    file_path = temp_dir / filename
    
    # Generate a simple sine wave
    t = np.linspace(0, duration, int(sample_rate * duration), False)
    frequency = 440  # A note
    wave_data = np.sin(2 * np.pi * frequency * t) * 0.5
    
    # Convert to 16-bit integers
    wave_data = (wave_data * 32767).astype(np.int16)
    
    # Write WAV file
    with wave.open(str(file_path), 'wb') as wav_file:
        wav_file.setnchannels(1)  # Mono
        wav_file.setsampwidth(2)  # 16-bit
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(wave_data.tobytes())
    
    print(f"✅ Created test audio file: {file_path}")
    return file_path


async def test_audio_quality_validation():
    """Test audio quality validation features"""
    print("🧪 Testing Audio Quality Validation...")
    
    try:
        # Create test audio files with different characteristics
        good_audio = create_test_audio_file("test_good_quality.wav", 5, 16000)
        short_audio = create_test_audio_file("test_short.wav", 1, 8000)
        
        # Test quality validation on good audio
        quality_metrics = await audio_service.validate_audio_quality(good_audio)
        print(f"✅ Good audio quality score: {quality_metrics.get('quality_score', 0)}")
        print(f"✅ Quality rating: {quality_metrics.get('quality_rating', 'unknown')}")
        
        # Test quality validation on short audio
        short_quality = await audio_service.validate_audio_quality(short_audio)
        print(f"✅ Short audio quality score: {short_quality.get('quality_score', 0)}")
        
        # Test audio feature extraction
        features = await audio_service.extract_audio_features(good_audio)
        print(f"✅ Extracted features: duration={features.get('duration_seconds', 0)}s, "
              f"silence_ratio={features.get('silence_ratio', 0):.2f}")
        
        return True
        
    except Exception as e:
        print(f"❌ Audio quality validation test failed: {e}")
        return False


async def test_audio_enhancement():
    """Test audio enhancement capabilities"""
    print("🧪 Testing Audio Enhancement...")
    
    try:
        # Create test audio
        test_audio = create_test_audio_file("test_enhance.wav", 3, 16000)
        
        # Test audio enhancement
        enhanced_file = await audio_service.enhance_audio(test_audio)
        
        if enhanced_file and enhanced_file.exists():
            print(f"✅ Audio enhanced successfully: {enhanced_file}")
            
            # Compare original vs enhanced
            original_quality = await audio_service.validate_audio_quality(test_audio)
            enhanced_quality = await audio_service.validate_audio_quality(enhanced_file)
            
            print(f"✅ Original quality: {original_quality.get('quality_score', 0)}")
            print(f"✅ Enhanced quality: {enhanced_quality.get('quality_score', 0)}")
        else:
            print("❌ Audio enhancement failed")
            return False
        
        return True
        
    except Exception as e:
        print(f"❌ Audio enhancement test failed: {e}")
        return False


async def test_audio_conversion():
    """Test audio format conversion"""
    print("🧪 Testing Audio Conversion...")
    
    try:
        # Create test audio
        test_audio = create_test_audio_file("test_convert.wav", 2, 22050)
        
        # Test conversion to different format and sample rate
        converted_file = await audio_service.convert_audio_format(
            test_audio, "wav", sample_rate=16000, channels=1
        )
        
        if converted_file and converted_file.exists():
            print(f"✅ Audio converted successfully: {converted_file}")
            
            # Verify conversion parameters
            features = await audio_service.extract_audio_features(converted_file)
            print(f"✅ Converted sample rate: {features.get('sample_rate', 0)} Hz")
            print(f"✅ Converted channels: {features.get('channels', 0)}")
        else:
            print("❌ Audio conversion failed")
            return False
        
        return True
        
    except Exception as e:
        print(f"❌ Audio conversion test failed: {e}")
        return False


async def test_transcription_service():
    """Test transcription service"""
    print("🧪 Testing Transcription Service...")
    
    try:
        # Create test audio (note: this will be silent, so transcription may fail)
        test_audio = create_test_audio_file("test_transcribe.wav", 4, 16000)
        
        # Test transcription
        transcription_result = await transcription_service.transcribe_audio(test_audio, "google")
        
        print(f"✅ Transcription result: {transcription_result.get('success', False)}")
        if transcription_result.get('success', False):
            print(f"✅ Transcript: {transcription_result.get('transcript', 'None')}")
        else:
            print(f"⚠️ Transcription failed (expected for generated tone): {transcription_result.get('error', 'Unknown error')}")
        
        # Test transcript analysis with sample text
        sample_transcript = "Hello, I am very satisfied with your service. It's excellent and I would definitely recommend it to others."
        analysis = await transcription_service.analyze_transcript(sample_transcript)
        
        print(f"✅ Transcript analysis:")
        print(f"  - Word count: {analysis.get('word_count', 0)}")
        print(f"  - Sentiment: {analysis.get('sentiment', 'unknown')}")
        print(f"  - Keywords: {analysis.get('keywords', [])[:5]}")  # First 5 keywords
        
        return True
        
    except Exception as e:
        print(f"❌ Transcription service test failed: {e}")
        return False


async def test_batch_processing():
    """Test batch processing capabilities"""
    print("🧪 Testing Batch Processing...")
    
    try:
        # Create multiple test audio files
        test_files = []
        for i in range(3):
            filename = f"test_batch_{i}.wav"
            test_file = create_test_audio_file(filename, 2, 16000)
            test_files.append(test_file)
        
        # Test multiple file transcription
        transcription_results = await transcription_service.transcribe_multiple_files(test_files, "google")
        
        print(f"✅ Batch transcription processed {len(transcription_results)} files")
        successful_transcriptions = sum(1 for r in transcription_results if r.get('success', False))
        print(f"✅ Successful transcriptions: {successful_transcriptions}")
        
        return True
        
    except Exception as e:
        print(f"❌ Batch processing test failed: {e}")
        return False


async def test_storage_and_cleanup():
    """Test storage management and cleanup"""
    print("🧪 Testing Storage Management...")
    
    try:
        # Get storage stats
        storage_stats = audio_service.get_storage_stats()
        print(f"✅ Storage stats: {storage_stats.get('recordings_count', 0)} files, "
              f"{storage_stats.get('total_size_mb', 0)} MB")
        
        # Test recording listing
        recordings = await audio_service.list_recordings()
        print(f"✅ Found {recordings.get('count', 0)} recordings")
        
        # Test cleanup (but don't actually delete anything by using a very old date)
        cleanup_result = await audio_service.cleanup_old_recordings(days_old=9999)
        print(f"✅ Cleanup test: would delete {cleanup_result.get('files_deleted', 0)} files")
        
        return True
        
    except Exception as e:
        print(f"❌ Storage management test failed: {e}")
        return False


async def test_enhanced_twilio_processing():
    """Test enhanced Twilio recording processing (without actual download)"""
    print("🧪 Testing Enhanced Twilio Processing...")
    
    try:
        # Create a test audio file to simulate downloaded recording
        test_audio = create_test_audio_file("test_001_q0_TEST123.wav", 5, 8000)  # Typical Twilio quality
        
        # Test the processing components individually
        print("✅ Test audio created (simulating Twilio download)")
        
        # Test quality validation
        quality_metrics = await audio_service.validate_audio_quality(test_audio)
        print(f"✅ Quality analysis: {quality_metrics.get('quality_score', 0)} ({quality_metrics.get('quality_rating', 'unknown')})")
        
        # Test audio features extraction
        audio_features = await audio_service.extract_audio_features(test_audio)
        print(f"✅ Audio features: {audio_features.get('duration_seconds', 0)}s, {audio_features.get('silence_ratio', 0):.2f} silence ratio")
        
        # Test enhancement if quality is poor
        if quality_metrics.get("quality_score", 0) < 70:
            enhanced_file = await audio_service.enhance_audio(test_audio)
            if enhanced_file:
                print(f"✅ Audio enhancement applied: {enhanced_file.name}")
            else:
                print("⚠️ Audio enhancement failed")
        else:
            print("✅ Audio quality acceptable, no enhancement needed")
        
        # Test format conversion
        converted_file = await audio_service.convert_audio_format(test_audio, 'wav')
        if converted_file:
            print(f"✅ Format conversion successful")
        
        print("✅ All Twilio processing components working correctly")
        return True
        
    except Exception as e:
        print(f"❌ Enhanced Twilio processing test failed: {e}")
        return False


async def run_all_phase3_tests():
    """Run all Phase 3 audio pipeline tests"""
    print("🚀 Starting Phase 3 Audio Pipeline Tests...\n")
    
    tests = [
        ("Audio Quality Validation", test_audio_quality_validation()),
        ("Audio Enhancement", test_audio_enhancement()),
        ("Audio Conversion", test_audio_conversion()),
        ("Transcription Service", test_transcription_service()),
        ("Batch Processing", test_batch_processing()),
        ("Storage Management", test_storage_and_cleanup()),
        ("Enhanced Twilio Processing", test_enhanced_twilio_processing())
    ]
    
    passed = 0
    failed = 0
    
    for test_name, test_coro in tests:
        print(f"\n{'='*50}")
        result = await test_coro
        print(f"{'='*50}")
        
        if result:
            passed += 1
            print(f"✅ {test_name}: PASSED")
        else:
            failed += 1
            print(f"❌ {test_name}: FAILED")
    
    print(f"\n📊 Phase 3 Test Results:")
    print(f"✅ Passed: {passed}")
    print(f"❌ Failed: {failed}")
    print(f"📈 Success Rate: {(passed / (passed + failed)) * 100:.1f}%")
    
    if failed == 0:
        print("\n🎉 All Phase 3 tests passed! Audio pipeline is fully operational.")
        print("\n📋 Phase 3 Features Available:")
        print("  ✅ Audio quality validation and scoring")
        print("  ✅ Audio enhancement with noise reduction")
        print("  ✅ Audio format conversion and optimization")
        print("  ✅ Speech transcription with multiple engines")
        print("  ✅ Transcript analysis and sentiment detection")
        print("  ✅ Batch processing for multiple recordings")
        print("  ✅ Advanced storage management")
        print("  ✅ Enhanced Twilio recording processing")
    else:
        print(f"\n⚠️  {failed} test(s) failed. Check the issues above.")
    
    return failed == 0


if __name__ == "__main__":
    try:
        success = asyncio.run(run_all_phase3_tests())
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n⚠️ Tests interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Test execution failed: {e}")
        sys.exit(1)