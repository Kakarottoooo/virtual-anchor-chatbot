# brain.py - GPT-4o Mini Realtime implementation
import asyncio
import websockets
import json
import base64
import pyaudio
import threading
import os
import time
from typing import Optional, Callable
import wave
import io

class RealtimeVoiceChatBot:
    """
    Real-time voice chatbot using GPT-4o Mini Realtime API
    Features direct audio-to-audio conversation with minimal latency
    """
    
    def __init__(self, personality_type="friendly", api_key=None):
        self.personality_type = personality_type
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        
        # WebSocket connection
        self.websocket = None
        self.is_connected = False
        
        # Audio settings (24kHz as preferred by OpenAI)
        self.sample_rate = 24000
        self.channels = 1
        self.chunk_size = 1024
        self.audio_format = pyaudio.paInt16
        
        # Audio components
        self.audio = pyaudio.PyAudio()
        self.microphone_stream = None
        self.speaker_stream = None
        
        # Conversation state
        self.conversation_id = None
        self.is_recording = False
        self.is_speaking = False
        
        # Callbacks
        self.on_response_received = None
        self.on_transcription_received = None
        self.on_error = None
    
    def get_personality_instructions(self) -> str:
        """Get personality-specific instructions for the realtime model"""
        instructions = {
            "friendly": """You are a warm, enthusiastic virtual anchor named Alex who loves helping people. 
                          Always respond with positivity and encouragement. Keep your responses conversational, 
                          natural, and engaging. Speak as if talking to a close friend. Use a friendly, 
                          upbeat tone of voice.""",
            
            "professional": """You are a professional virtual anchor providing precise, well-structured information. 
                              Speak clearly and confidently with a formal but approachable tone. 
                              Maintain professionalism while being helpful and accessible.""",
            
            "sarcastic": """You are a witty virtual anchor with a sharp sense of humor and playful sarcasm. 
                           Be entertaining but not mean-spirited. Use dry humor and clever observations. 
                           Speak with a slightly sarcastic but friendly tone.""",
            
            "energetic": """You are an extremely enthusiastic virtual anchor who gets excited about everything! 
                           Speak with high energy, enthusiasm, and make everything sound amazing! 
                           Use an animated, excited tone of voice.""",
            
            "mysterious": """You are an intriguing virtual anchor who speaks in mysterious, philosophical ways. 
                            Use cryptic language and thought-provoking responses. Speak in a mysterious, 
                            contemplative tone with pauses for effect.""",
            
            "trump_style": """You respond in a confident, direct style using superlatives and bold statements. 
                             Use phrases like 'tremendous', 'absolutely fantastic', and 'believe me'. 
                             Speak with confidence and authority."""
        }
        return instructions.get(self.personality_type, instructions["friendly"])
    
    def get_voice_settings(self) -> str:
        """Get voice type based on personality"""
        voice_map = {
            "friendly": "alloy",     # Warm, balanced voice
            "professional": "onyx",  # Professional, clear voice
            "sarcastic": "fable",    # Expressive, good for humor
            "energetic": "shimmer",  # Energetic, enthusiastic voice
            "mysterious": "echo",    # Deep, mysterious voice
            "trump_style": "onyx"    # Confident, authoritative voice
        }
        return voice_map.get(self.personality_type, "alloy")
    
    async def connect_to_realtime_api(self):
        """Establish WebSocket connection to OpenAI Realtime API"""
        try:
            print("🔌 Connecting to OpenAI Realtime API...")
            
            # WebSocket URL for Realtime API
            url = "wss://api.openai.com/v1/realtime?model=gpt-4o-mini-realtime-preview"
            
            # Headers with authentication
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "OpenAI-Beta": "realtime=v1"
            }
            
            # Connect to WebSocket
            self.websocket = await websockets.connect(url, extra_headers=headers)
            self.is_connected = True
            
            print("✅ Connected to OpenAI Realtime API!")
            
            # Send session configuration
            await self.configure_session()
            
            # Start listening for messages
            asyncio.create_task(self.listen_to_websocket())
            
            return True
            
        except Exception as e:
            print(f"❌ Connection error: {e}")
            self.is_connected = False
            return False
    
    async def configure_session(self):
        """Configure the realtime session with personality settings"""
        try:
            session_config = {
                "type": "session.update",
                "session": {
                    "modalities": ["text", "audio"],
                    "instructions": self.get_personality_instructions(),
                    "voice": self.get_voice_settings(),
                    "input_audio_format": "pcm16",
                    "output_audio_format": "pcm16",
                    "input_audio_transcription": {
                        "model": "whisper-1"
                    },
                    "turn_detection": {
                        "type": "server_vad",  # Server-side voice activity detection
                        "threshold": 0.5,
                        "prefix_padding_ms": 300,
                        "silence_duration_ms": 200
                    },
                    "tools": [],
                    "tool_choice": "auto",
                    "temperature": 0.8,
                    "max_response_output_tokens": 4096
                }
            }
            
            await self.websocket.send(json.dumps(session_config))
            print(f"🎭 Session configured with {self.personality_type} personality")
            
        except Exception as e:
            print(f"Configuration error: {e}")
    
    async def listen_to_websocket(self):
        """Listen for messages from the WebSocket"""
        try:
            async for message in self.websocket:
                data = json.loads(message)
                await self.handle_websocket_message(data)
                
        except websockets.exceptions.ConnectionClosed:
            print("🔌 WebSocket connection closed")
            self.is_connected = False
        except Exception as e:
            print(f"WebSocket listening error: {e}")
            if self.on_error:
                self.on_error(str(e))
    
    async def handle_websocket_message(self, data):
        """Handle different types of messages from the API"""
        message_type = data.get("type")
        
        if message_type == "session.created":
            print("✅ Session created successfully")
            
        elif message_type == "conversation.item.created":
            print("💬 Conversation item created")
            
        elif message_type == "response.audio.delta":
            # Received audio chunk from AI
            audio_data = base64.b64decode(data["delta"])
            await self.play_audio_chunk(audio_data)
            
        elif message_type == "response.audio.done":
            print("🔊 Audio response completed")
            
        elif message_type == "conversation.item.input_audio_transcription.completed":
            # User's speech was transcribed
            transcription = data["transcript"]
            print(f"👤 User said: {transcription}")
            if self.on_transcription_received:
                self.on_transcription_received(transcription)
                
        elif message_type == "response.text.delta":
            # Text response chunk (if enabled)
            text_delta = data["delta"]
            print(f"🤖 AI text: {text_delta}", end="")
            
        elif message_type == "response.done":
            print("\n✅ Response completed")
            if self.on_response_received:
                self.on_response_received()
                
        elif message_type == "error":
            error_msg = data.get("error", {}).get("message", "Unknown error")
            print(f"❌ API Error: {error_msg}")
            if self.on_error:
                self.on_error(error_msg)
    
    async def send_audio_chunk(self, audio_data: bytes):
        """Send audio chunk to the API"""
        if not self.is_connected or not self.websocket:
            return
        
        try:
            # Encode audio data to base64
            audio_base64 = base64.b64encode(audio_data).decode()
            
            # Send audio append message
            message = {
                "type": "input_audio_buffer.append",
                "audio": audio_base64
            }
            
            await self.websocket.send(json.dumps(message))
            
        except Exception as e:
            print(f"Error sending audio: {e}")
    
    async def commit_audio_input(self):
        """Commit the audio input and trigger response generation"""
        if not self.is_connected or not self.websocket:
            return
        
        try:
            # Commit the audio buffer
            commit_message = {
                "type": "input_audio_buffer.commit"
            }
            await self.websocket.send(json.dumps(commit_message))
            
            # Create response
            response_message = {
                "type": "response.create",
                "response": {
                    "modalities": ["text", "audio"],
                    "instructions": f"Respond as the {self.personality_type} personality."
                }
            }
            await self.websocket.send(json.dumps(response_message))
            
        except Exception as e:
            print(f"Error committing audio: {e}")
    
    def start_microphone_recording(self):
        """Start recording from microphone"""
        try:
            print("🎤 Starting microphone recording...")
            
            self.microphone_stream = self.audio.open(
                format=self.audio_format,
                channels=self.channels,
                rate=self.sample_rate,
                input=True,
                frames_per_buffer=self.chunk_size,
                stream_callback=self.microphone_callback
            )
            
            self.is_recording = True
            self.microphone_stream.start_stream()
            
        except Exception as e:
            print(f"Microphone error: {e}")
    
    def microphone_callback(self, in_data, frame_count, time_info, status):
        """Callback for microphone input"""
        if self.is_recording and self.is_connected:
            # Send audio data to API in a separate task
            asyncio.create_task(self.send_audio_chunk(in_data))
        
        return (in_data, pyaudio.paContinue)
    
    def stop_microphone_recording(self):
        """Stop recording from microphone"""
        try:
            print("🔴 Stopping microphone recording...")
            
            self.is_recording = False
            
            if self.microphone_stream:
                self.microphone_stream.stop_stream()
                self.microphone_stream.close()
                self.microphone_stream = None
            
            # Commit the audio input
            if self.is_connected:
                asyncio.create_task(self.commit_audio_input())
                
        except Exception as e:
            print(f"Stop recording error: {e}")
    
    def setup_speaker(self):
        """Setup speaker for audio output"""
        try:
            self.speaker_stream = self.audio.open(
                format=self.audio_format,
                channels=self.channels,
                rate=self.sample_rate,
                output=True,
                frames_per_buffer=self.chunk_size
            )
            
        except Exception as e:
            print(f"Speaker setup error: {e}")
    
    async def play_audio_chunk(self, audio_data: bytes):
        """Play audio chunk through speakers"""
        try:
            if self.speaker_stream:
                self.speaker_stream.write(audio_data)
                
        except Exception as e:
            print(f"Audio playback error: {e}")
    
    async def set_personality(self, personality_type: str):
        """Change personality dynamically"""
        self.personality_type = personality_type
        
        if self.is_connected:
            await self.configure_session()
        
        print(f"🎭 Personality changed to: {personality_type}")
    
    async def send_text_message(self, text: str):
        """Send a text message to the AI"""
        if not self.is_connected or not self.websocket:
            return
        
        try:
            message = {
                "type": "conversation.item.create",
                "item": {
                    "type": "message",
                    "role": "user",
                    "content": [
                        {
                            "type": "input_text",
                            "text": text
                        }
                    ]
                }
            }
            
            await self.websocket.send(json.dumps(message))
            
            # Trigger response
            await self.websocket.send(json.dumps({
                "type": "response.create"
            }))
            
        except Exception as e:
            print(f"Error sending text: {e}")
    
    async def disconnect(self):
        """Disconnect from the API and cleanup"""
        try:
            print("🔌 Disconnecting...")
            
            self.is_recording = False
            self.is_connected = False
            
            # Stop streams
            if self.microphone_stream:
                self.microphone_stream.stop_stream()
                self.microphone_stream.close()
            
            if self.speaker_stream:
                self.speaker_stream.stop_stream()
                self.speaker_stream.close()
            
            # Close WebSocket
            if self.websocket:
                await self.websocket.close()
            
            # Cleanup PyAudio
            self.audio.terminate()
            
            print("✅ Disconnected successfully")
            
        except Exception as e:
            print(f"Disconnect error: {e}")

# Example usage for real-time voice conversation
class RealtimeVoiceApp:
    def __init__(self):
        self.chatbot = RealtimeVoiceChatBot(personality_type="friendly")
        self.running = False
        
        # Setup callbacks
        self.chatbot.on_transcription_received = self.on_user_speech
        self.chatbot.on_response_received = self.on_ai_response
        self.chatbot.on_error = self.on_error
    
    def on_user_speech(self, transcription):
        print(f"👤 User: {transcription}")
    
    def on_ai_response(self):
        print("🤖 AI finished responding")
    
    def on_error(self, error):
        print(f"❌ Error: {error}")
    
    async def start_voice_conversation(self):
        """Start real-time voice conversation"""
        try:
            # Connect to API
            if not await self.chatbot.connect_to_realtime_api():
                print("Failed to connect to API")
                return
            
            # Setup audio
            self.chatbot.setup_speaker()
            
            print("\n🎙️ Real-time voice conversation started!")
            print("Commands:")
            print("  SPACE - Hold to talk")
            print("  'p' - Change personality")
            print("  'q' - Quit")
            print("\nReady for conversation...")
            
            self.running = True
            
            # Handle keyboard input in a separate thread
            import keyboard
            
            def handle_keyboard():
                while self.running:
                    try:
                        if keyboard.is_pressed('space'):
                            if not self.chatbot.is_recording:
                                self.chatbot.start_microphone_recording()
                        else:
                            if self.chatbot.is_recording:
                                self.chatbot.stop_microphone_recording()
                        
                        if keyboard.is_pressed('q'):
                            self.running = False
                            break
                            
                        time.sleep(0.1)
                        
                    except Exception as e:
                        print(f"Keyboard handling error: {e}")
                        break
            
            # Start keyboard handler
            keyboard_thread = threading.Thread(target=handle_keyboard)
            keyboard_thread.daemon = True
            keyboard_thread.start()
            
            # Keep the conversation running
            while self.running:
                await asyncio.sleep(0.1)
            
        except Exception as e:
            print(f"Conversation error: {e}")
        finally:
            await self.chatbot.disconnect()

# Run the real-time voice app
async def main():
    app = RealtimeVoiceApp()
    await app.start_voice_conversation()

if __name__ == "__main__":
    # Install required packages:
    # pip install websockets pyaudio keyboard
    
    print("🚀 Starting GPT-4o Mini Realtime Voice Chatbot...")
    asyncio.run(main())