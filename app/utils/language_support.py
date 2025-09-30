"""
Language support utilities for Voice Agent
Provides text templates and voice configurations for different languages
"""

from typing import Dict, Any
from app.config.settings import settings


class LanguageSupport:
    """Language support for voice messages"""
    
    # Language-specific text templates
    TEMPLATES = {
        "en": {
            "greeting": "Hello {name}. This is an automated survey from our company. We have {question_count} questions for you. Please stay on the line. Press any key to continue or hang up to cancel.",
            "question_intro": "Question {question_number} of {total_questions}. {question} Please speak your answer after the beep. Press pound when finished.",
            "completion": "Thank you {name} for completing our survey. Your responses have been recorded. Have a great day!",
            "error": "We're sorry, there was an error processing your call. Please try again later.",
            "technical_issue": "We're sorry, there was a technical issue. Please try again later."
        },
        "hi": {
            "greeting": "नमस्ते {name}। यह हमारी कंपनी का एक स्वचालित सर्वेक्षण है। हमारे पास आपके लिए {question_count} प्रश्न हैं। कृपया लाइन पर रुकें। जारी रखने के लिए कोई भी बटन दबाएं या रद्द करने के लिए फोन काट दें।",
            "question_intro": "प्रश्न {question_number} में से {total_questions}। {question} कृपया बीप के बाद अपना उत्तर बोलें। समाप्त होने पर हैश दबाएं।",
            "completion": "धन्यवाद {name} हमारा सर्वेक्षण पूरा करने के लिए। आपके उत्तर रिकॉर्ड कर लिए गए हैं। आपका दिन शुभ हो!",
            "error": "हमें खुशी है कि आपकी कॉल प्रोसेसिंग में त्रुटि हुई है। कृपया बाद में पुनः प्रयास करें।",
            "technical_issue": "हमें खुशी है कि एक तकनीकी समस्या हुई है। कृपया बाद में पुनः प्रयास करें।"
        }
    }
    
    # Voice configurations for different languages
    VOICES = {
        "en": {
            "google_standard": "Google.en-US-Standard-A",
            "google_wavenet": "Google.en-US-Wavenet-A", 
            "google_neural": "Google.en-US-Neural2-A",
            "google_chirp": "Google.en-US-Chirp3-HD-Leda",
            "twilio": "alice"
        },
        "hi": {
            "google_standard": "Google.hi-IN-Standard-A",
            "google_wavenet": "Google.hi-IN-Wavenet-A",
            "google_neural": "Google.hi-IN-Neural2-A",
            "twilio": "alice"  # Fallback, limited Hindi support
        }
    }
    
    @classmethod
    def get_text(cls, key: str, language: str = None, **kwargs) -> str:
        """Get localized text template with variable substitution"""
        if language is None:
            language = settings.default_language
            
        # Fallback to English if language not supported
        if language not in cls.TEMPLATES:
            language = "en"
            
        template = cls.TEMPLATES[language].get(key, cls.TEMPLATES["en"][key])
        
        try:
            return template.format(**kwargs)
        except KeyError as e:
            # If formatting fails, return template as-is
            return template
    
    @classmethod
    def get_voice(cls, language: str = None, voice_type: str = "google_standard") -> str:
        """Get appropriate voice for language"""
        if language is None:
            language = settings.default_language
            
        # Fallback to English if language not supported
        if language not in cls.VOICES:
            language = "en"
            
        voices = cls.VOICES[language]
        
        # Try to get requested voice type, fallback to standard
        voice = voices.get(voice_type, voices.get("google_standard", voices.get("twilio", "alice")))
        
        return voice
    
    @classmethod
    def get_supported_languages(cls) -> list:
        """Get list of supported languages"""
        return list(cls.TEMPLATES.keys())
    
    @classmethod
    def is_language_supported(cls, language: str) -> bool:
        """Check if language is supported"""
        return language in cls.TEMPLATES
    
    @classmethod
    def get_language_info(cls, language: str = None) -> Dict[str, Any]:
        """Get language information including available voices"""
        if language is None:
            language = settings.default_language
            
        if not cls.is_language_supported(language):
            language = "en"
            
        return {
            "language": language,
            "language_name": {
                "en": "English",
                "hi": "हिंदी (Hindi)"
            }.get(language, language),
            "available_voices": list(cls.VOICES[language].keys()),
            "default_voice": cls.get_voice(language),
            "sample_templates": {
                key: template for key, template in cls.TEMPLATES[language].items()
            }
        }


# Convenience function for backward compatibility
def get_localized_text(key: str, language: str = None, **kwargs) -> str:
    """Get localized text - convenience function"""
    return LanguageSupport.get_text(key, language, **kwargs)


def get_language_voice(language: str = None, voice_type: str = "google_standard") -> str:
    """Get voice for language - convenience function"""
    return LanguageSupport.get_voice(language, voice_type)