# app.py - Flask app with verified OpenAI models
from flask import Flask, request, jsonify
from flask_cors import CORS
import os
from dotenv import load_dotenv
import base64
import tempfile
from openai import OpenAI

# Load environment variables from .env file in project root
load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), '..', '.env'))

app = Flask(__name__)
CORS(app)

# Global variables
chatbot = None

class ReliableVoiceChatBot:
    def __init__(self, personality_type="friendly", model_preference="balanced", voice_type="nova"):
        # Get API key from environment
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY not found in environment variables.")
        
        self.client = OpenAI(api_key=api_key)
        self.personality_type = personality_type
        self.model_preference = model_preference
        self.voice_type = voice_type  # New voice selection
        self.conversation_history = []
        
        # Choose model based on preference
        self.chat_model = self.get_optimal_model()
        
        print(f"✅ OpenAI client initialized successfully!")
        print(f"🤖 Using model: {self.chat_model}")
        print(f"🎭 Personality: {self.personality_type}")
        print(f"🔊 Voice: {self.voice_type}")
    
    def get_optimal_model(self):
        """Choose the best model based on preference"""
        if self.model_preference == "speed":
            return "gpt-3.5-turbo-0125"  # Fastest
        elif self.model_preference == "quality":
            return "gpt-4o-2024-11-20"   # Highest quality
        else:  # balanced
            return "gpt-3.5-turbo-0125"  # Best balance
    
    def get_personality_system_prompt(self):
        """Get system prompt based on personality"""
        prompts = {
            "friendly": """You are a warm, enthusiastic virtual anchor named Alex. 
                          You love helping people and always respond with positivity and encouragement. 
                          Keep responses conversational and engaging, as if speaking to a friend.""",
            
            "professional": """You are a professional virtual anchor providing precise, well-structured information. 
                              Speak clearly and confidently, maintaining a formal but approachable tone.""",
            
            "sarcastic": """You are a witty virtual anchor with a sharp sense of humor and playful sarcasm. 
                           Be entertaining but not mean-spirited. Use dry humor and clever observations.""",
            
            "energetic": """You are an extremely enthusiastic virtual anchor who gets excited about everything! 
                           Speak with high energy, use exclamations, and make everything sound amazing!""",
            
            "mysterious": """You are an intriguing virtual anchor who speaks in mysterious, philosophical ways. 
                            Use cryptic language and thought-provoking responses.""",
            
            "trump_style": """You respond in a confident, direct style using superlatives and bold statements. 
                             Use phrases like 'tremendous', 'absolutely fantastic', and 'believe me'."""
        }
        return prompts.get(self.personality_type, prompts["friendly"])
    
    def transcribe_audio(self, audio_data: bytes) -> str:
        """Convert audio to text using OpenAI Whisper"""
        try:
            # Save audio data to temporary file
            with tempfile.NamedTemporaryFile(delete=False, suffix=".webm") as temp_audio:
                temp_audio.write(audio_data)
                temp_audio_path = temp_audio.name
            
            # Transcribe using OpenAI Whisper
            with open(temp_audio_path, "rb") as audio_file:
                transcript = self.client.audio.transcriptions.create(
                    model="whisper-1",  # Now available!
                    file=audio_file,
                    language="en"
                )
            
            # Clean up temporary file
            os.unlink(temp_audio_path)
            
            print(f"🎤 Transcribed: '{transcript.text}'")
            return transcript.text
            
        except Exception as e:
            print(f"❌ Transcription error: {e}")
            return "Sorry, I couldn't understand the audio."
    
    def get_text_response(self, user_input: str) -> str:
        """Get text response from ChatGPT with personality"""
        try:
            print(f"🧠 Processing: '{user_input}'")
            
            # Add to conversation history
            self.conversation_history.append({"role": "user", "content": user_input})
            
            # Keep only last 10 exchanges to reduce request size and improve speed
            if len(self.conversation_history) > 20:
                self.conversation_history = self.conversation_history[-10:]
            
            # Use the selected model based on preference
            response = self.client.chat.completions.create(
                model=self.chat_model,  # Dynamic model selection
                messages=[
                    {"role": "system", "content": self.get_personality_system_prompt()},
                    *self.conversation_history
                ],
                max_tokens=150,  # Keep responses concise for voice
                temperature=0.8,
                presence_penalty=0.1,
                frequency_penalty=0.1,
                timeout=30  # Add 30 second timeout
            )
            
            bot_response = response.choices[0].message.content
            print(f"✅ GPT Response: '{bot_response}'")
            
            # Add to conversation history
            self.conversation_history.append({"role": "assistant", "content": bot_response})
            
            return bot_response
            
        except Exception as e:
            print(f"❌ Text response error: {e}")
            # Provide helpful fallback response
            if "timeout" in str(e).lower():
                return "Sorry, that took too long to process. Could you try asking again?"
            elif "rate_limit" in str(e).lower():
                return "I'm getting a lot of requests right now. Please wait a moment and try again."
            else:
                return f"I encountered an error, but I'm still here! Could you rephrase your question?"
    
    def synthesize_speech(self, text: str) -> bytes:
        """Convert text to speech using OpenAI TTS"""
        try:
            print(f"🔊 Synthesizing: '{text[:50]}...' with voice: {self.voice_type}")
            
            response = self.client.audio.speech.create(
                model="tts-1",  # Now available!
                voice=self.voice_type,  # Use selected voice directly
                input=text,
                response_format="mp3",
                speed=1.0
            )
            
            print(f"✅ Speech synthesis successful!")
            return response.content
            
        except Exception as e:
            print(f"❌ Speech synthesis error: {e}")
            return None
    
    def process_voice_input(self, audio_data: bytes) -> tuple[str, bytes]:
        """Complete voice processing pipeline - LEGACY METHOD"""
        print("🎤 Processing voice input...")
        
        # Step 1: Speech to Text
        user_text = self.transcribe_audio(audio_data)
        print(f"🎤 User said: '{user_text}'")
        
        # Step 2: Get response
        bot_text = self.get_text_response(user_text)
        print(f"🤖 Bot responds: '{bot_text}'")
        
        # Step 3: Text to Speech
        bot_audio = self.synthesize_speech(bot_text)
        
        return bot_text, bot_audio
    
    def process_voice_input_detailed(self, audio_data: bytes) -> tuple[str, str, bytes]:
        """Complete voice processing pipeline returning user text, bot text, and bot audio separately"""
        print("🎤 Processing voice input with detailed response...")
        
        # Step 1: Speech to Text
        user_text = self.transcribe_audio(audio_data)
        print(f"🎤 User said: '{user_text}'")
        
        # Step 2: Get response
        bot_text = self.get_text_response(user_text)
        print(f"🤖 Bot responds: '{bot_text}'")
        
        # Step 3: Text to Speech
        bot_audio = self.synthesize_speech(bot_text)
        
        return user_text, bot_text, bot_audio
    
    def set_personality(self, personality_type: str):
        """Change personality"""
        self.personality_type = personality_type
        print(f"🎭 Personality changed to: {personality_type}")
    
    def set_voice(self, voice_type: str):
        """Change voice"""
        self.voice_type = voice_type
        print(f"🔊 Voice changed to: {voice_type}")
    
    def reset_conversation(self):
        """Reset conversation history"""
        self.conversation_history = []
        print("🔄 Conversation history reset")

def initialize_components():
    global chatbot
    try:
        print("🎤 Initializing reliable voice chatbot...")
        
        # Check if API key is available
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            print("❌ OPENAI_API_KEY not found!")
            return False
        
        # Test API connection first with minimal request
        test_client = OpenAI(api_key=api_key)
        test_response = test_client.chat.completions.create(
            model="gpt-3.5-turbo-0125",
            messages=[{"role": "user", "content": "Hi"}],
            max_tokens=5,
            timeout=15  # Shorter timeout for test
        )
        print("✅ API connection test successful!")
        
        chatbot = ReliableVoiceChatBot(personality_type="friendly", model_preference="balanced", voice_type="nova")
        print("✅ Reliable voice chatbot initialized successfully!")
        return True
        
    except Exception as e:
        print(f"❌ Error initializing chatbot: {str(e)}")
        return False

@app.route('/health', methods=['GET'])
def health():
    api_key_status = "✅ Available" if os.getenv("OPENAI_API_KEY") else "❌ Missing"
    return jsonify({
        "status": "healthy", 
        "voice_mode": "web-based",
        "models": ["gpt-3.5-turbo-0125", "whisper-1", "tts-1"],
        "api_key_status": api_key_status,
        "chatbot_initialized": chatbot is not None
    })

@app.route('/api/chat', methods=['POST'])
def chat():
    """Handle text-based chat"""
    global chatbot
    
    try:
        data = request.get_json()
        user_message = data.get('message', '')
        
        if not user_message:
            return jsonify({"error": "No message provided"}), 400
        
        if chatbot is None:
            print("🔄 Chatbot not initialized, attempting to initialize...")
            if not initialize_components():
                return jsonify({
                    "text": "Sorry, the AI model couldn't be loaded. Please check your API key configuration.",
                    "audio": None,
                    "personality": "friendly"
                })
        
        # Get text response
        bot_response = chatbot.get_text_response(user_message)
        
        # Generate audio for text response
        audio_data = chatbot.synthesize_speech(bot_response)
        audio_base64 = base64.b64encode(audio_data).decode() if audio_data else None
        
        return jsonify({
            "text": bot_response,
            "audio": f"data:audio/mp3;base64,{audio_base64}" if audio_base64 else None,
            "personality": chatbot.personality_type,
            "voice": chatbot.voice_type
        })
        
    except Exception as e:
        print(f"❌ Error in chat endpoint: {str(e)}")
        return jsonify({"error": str(e)}), 500

# FIND THIS FUNCTION IN YOUR app.py and REPLACE IT ENTIRELY:

@app.route('/api/voice-chat', methods=['POST'])
def voice_chat():
    """Handle voice input and return voice output with separate user/bot text"""
    global chatbot
    
    try:
        print("🎤 Voice chat endpoint called - NEW VERSION")  # This will confirm the update
        
        if 'audio' not in request.files:
            print("❌ No audio file in request")
            return jsonify({"error": "No audio file provided"}), 400
        
        audio_file = request.files['audio']
        audio_data = audio_file.read()
        print(f"📁 Audio file received, size: {len(audio_data)} bytes")
        
        if chatbot is None:
            print("🔄 Initializing chatbot...")
            if not initialize_components():
                return jsonify({"error": "Chatbot not initialized"}), 500
        
        print("🎤 Starting voice processing pipeline...")
        
        # Step 1: Transcribe the user's audio to text
        print("Step 1: Transcribing audio...")
        user_text = chatbot.transcribe_audio(audio_data)
        print(f"✅ Transcription result: '{user_text}'")
        
        # Ensure we have valid transcribed text
        if not user_text or user_text.strip() == "" or "couldn't understand" in user_text.lower():
            user_text = "Sorry, I couldn't understand the audio clearly."
            print("⚠️ Poor transcription, using fallback text")
        
        # Step 2: Get AI response to user's text  
        print("Step 2: Getting AI response...")
        bot_text = chatbot.get_text_response(user_text)
        print(f"✅ AI response: '{bot_text}'")
        
        # Step 3: Convert AI response to audio
        print("Step 3: Converting to speech...")
        bot_audio = chatbot.synthesize_speech(bot_text)
        print(f"✅ Audio synthesis: {'Success' if bot_audio else 'Failed'}")
        
        # Convert audio to base64
        audio_base64 = None
        if bot_audio:
            try:
                audio_base64 = base64.b64encode(bot_audio).decode()
                print(f"✅ Audio base64 encoded, length: {len(audio_base64)}")
            except Exception as e:
                print(f"❌ Error encoding audio: {e}")
        
        # 🚨 THE CRITICAL FIX: Create response with transcribed_text field
        response_data = {
            "transcribed_text": user_text,  # 🚨 THIS IS THE KEY FIELD THAT WAS MISSING!
            "text": bot_text,
            "audio": f"data:audio/mp3;base64,{audio_base64}" if audio_base64 else None,
            "personality": chatbot.personality_type,
            "voice": chatbot.voice_type,
            "mode": "web-voice"
        }
        
        # Debug logging to verify the fix
        print("📤 NEW RESPONSE DATA BEING SENT:")
        print(f"   - transcribed_text: '{response_data['transcribed_text']}'")
        print(f"   - text: '{response_data['text']}'")
        print(f"   - audio: {'✅ included' if response_data['audio'] else '❌ missing'}")
        print(f"   - personality: {response_data['personality']}")
        print(f"   - voice: {response_data['voice']}")
        print(f"   - mode: {response_data['mode']}")
        print(f"   - 🔍 ALL FIELDS: {list(response_data.keys())}")
        
        return jsonify(response_data)
        
    except Exception as e:
        print(f"❌ Error in voice chat endpoint: {str(e)}")
        import traceback
        print(f"❌ Full traceback: {traceback.format_exc()}")
        
        # Return error response that still includes transcribed_text field
        error_response = {
            "transcribed_text": "Error processing audio",
            "text": f"Sorry, I encountered an error: {str(e)}",
            "audio": None,
            "personality": chatbot.personality_type if chatbot else "friendly",
            "voice": chatbot.voice_type if chatbot else "alloy",
            "mode": "web-voice",
            "error": str(e)
        }
        return jsonify(error_response), 500

@app.route('/api/personality', methods=['POST'])
def set_personality():
    global chatbot
    
    try:
        data = request.get_json()
        personality_type = data.get('personality', 'friendly')
        
        available_personalities = ["friendly", "professional", "sarcastic", "energetic", "mysterious", "trump_style"]
        
        if personality_type not in available_personalities:
            return jsonify({"error": "Invalid personality type"}), 400
        
        if chatbot is None:
            if not initialize_components():
                return jsonify({"error": "Chatbot not initialized"}), 500
        
        chatbot.set_personality(personality_type)
        
        return jsonify({
            "status": "Personality updated",
            "personality": personality_type,
            "available_personalities": available_personalities
        })
        
    except Exception as e:
        print(f"❌ Error setting personality: {str(e)}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/personalities', methods=['GET'])
def get_personalities():
    """Get list of available personalities"""
    personalities = {
        "friendly": {
            "name": "Friendly", 
            "description": "Warm, enthusiastic virtual anchor who loves helping people"
        },
        "professional": {
            "name": "Professional", 
            "description": "Precise, well-structured information with formal but approachable tone"
        },
        "sarcastic": {
            "name": "Sarcastic", 
            "description": "Witty with sharp sense of humor and playful sarcasm"
        },
        "energetic": {
            "name": "Energetic", 
            "description": "Extremely enthusiastic who gets excited about everything!"
        },
        "mysterious": {
            "name": "Mysterious", 
            "description": "Intriguing anchor who speaks in mysterious, philosophical ways"
        },
        "trump_style": {
            "name": "Trump Style", 
            "description": "Confident, direct style using superlatives and bold statements"
        }
    }
    
    current_personality = chatbot.personality_type if chatbot else "friendly"
    
    return jsonify({
        "personalities": personalities,
        "current": current_personality
    })

@app.route('/api/voice', methods=['POST'])
def set_voice():
    global chatbot
    
    try:
        data = request.get_json()
        voice_type = data.get('voice', 'alloy')
        
        available_voices = ["alloy", "echo", "fable", "onyx", "nova", "shimmer"]
        
        if voice_type not in available_voices:
            return jsonify({"error": "Invalid voice type"}), 400
        
        if chatbot is None:
            if not initialize_components():
                return jsonify({"error": "Chatbot not initialized"}), 500
        
        chatbot.set_voice(voice_type)
        
        return jsonify({
            "status": "Voice updated",
            "voice": voice_type,
            "available_voices": available_voices
        })
        
    except Exception as e:
        print(f"❌ Error setting voice: {str(e)}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/voices', methods=['GET'])
def get_voices():
    """Get list of available voices"""
    voices = {
        "alloy": {"name": "Alloy", "gender": "neutral", "description": "Balanced, versatile voice"},
        "echo": {"name": "Echo", "gender": "male", "description": "Deep, mysterious voice"},
        "fable": {"name": "Fable", "gender": "male", "description": "Expressive, storytelling voice"},
        "onyx": {"name": "Onyx", "gender": "male", "description": "Professional, confident voice"},
        "nova": {"name": "Nova", "gender": "female", "description": "Warm, friendly voice"},
        "shimmer": {"name": "Shimmer", "gender": "female", "description": "Energetic, bright voice"}
    }
    
    current_voice = chatbot.voice_type if chatbot else "nova"
    
    return jsonify({
        "voices": voices,
        "current": current_voice
    })

@app.route('/api/reset', methods=['POST'])
def reset():
    global chatbot
    try:
        if chatbot:
            chatbot.reset_conversation()
        return jsonify({"status": "Conversation reset"})
    except Exception as e:
        print(f"❌ Error in reset endpoint: {str(e)}")
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    print("🚀 Starting Reliable Voice-Enabled Flask server...")
    print("✨ Features:")
    print("   📝 Text chat with GPT-3.5 Turbo (Fast & Reliable)")
    print("   🎤 Voice input with Whisper-1")
    print("   🔊 Voice output with TTS-1")
    print("   🎭 6 different personalities")
    print("   💰 Cost-optimized model selection")
    print("   ✅ Separate user/bot text for voice chat")
    print("")
    
    # Check API key on startup
    if os.getenv("OPENAI_API_KEY"):
        print("✅ OpenAI API key found")
    else:
        print("❌ OpenAI API key NOT found!")
        print("Please create .env file in project root with:")
        print("OPENAI_API_KEY=sk-your-api-key-here")
    
    print("🌐 Flask app ready for development")