from gtts import gTTS
import os
import time
import base64

class VoiceSynthesizer:
    def __init__(self, output_dir='./static/audio'):
        # Create output directory if it doesn't exist
        os.makedirs(output_dir, exist_ok=True)
        self.output_dir = output_dir
    
    def synthesize(self, text):
        # Generate unique filename based on timestamp
        timestamp = int(time.time())
        output_file = f"{self.output_dir}/response_{timestamp}.mp3"
        
        # Generate audio file
        tts = gTTS(text=text, lang='en', slow=False)
        tts.save(output_file)
        
        # Return the path to the generated audio file
        return output_file
    
    def synthesize_to_base64(self, text):
        # Generate temporary file
        temp_file = f"temp_{int(time.time())}.mp3"
        
        # Generate audio file
        tts = gTTS(text=text, lang='en', slow=False)
        tts.save(temp_file)
        
        # Read file as binary and convert to base64
        with open(temp_file, 'rb') as file:
            audio_data = file.read()
            base64_audio = base64.b64encode(audio_data).decode('utf-8')
        
        # Clean up temp file
        os.remove(temp_file)
        
        return f"data:audio/mp3;base64,{base64_audio}"