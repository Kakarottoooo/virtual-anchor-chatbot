import React, { useState, useRef, useEffect } from 'react';
import type { FormEvent } from 'react';
import axios from 'axios';
import './App.css';

interface Message {
  text: string;
  sender: 'user' | 'bot';
  audio?: string;
}

interface ApiResponse {
  text: string;
  audio: string | null;
  personality?: string;
  voice?: string;
  transcribed_text?: string; // Add this to handle user's transcribed speech
  user_text?: string; // Alternative field name for transcribed text
}

interface PersonalitiesResponse {
  personalities: PersonalityMap;
  current: string;
}

interface VoicesResponse {
  voices: VoiceMap;
  current: string;
}

interface PersonalityInfo {
  name: string;
  description: string;
}

interface PersonalityMap {
  [key: string]: PersonalityInfo;
}

interface VoiceInfo {
  name: string;
  gender: string;
  description: string;
}

interface VoiceMap {
  [key: string]: VoiceInfo;
}

function App() {
  const [input, setInput] = useState<string>('');
  const [messages, setMessages] = useState<Message[]>([]);
  const [loading, setLoading] = useState<boolean>(false);
  const [speaking, setSpeaking] = useState<boolean>(false);
  const [darkMode, setDarkMode] = useState<boolean>(false);
  
  // Voice recording states
  const [isRecording, setIsRecording] = useState<boolean>(false);
  const [isListening, setIsListening] = useState<boolean>(false);
  const [isProcessingVoice, setIsProcessingVoice] = useState<boolean>(false);
  const [mediaRecorder, setMediaRecorder] = useState<MediaRecorder | null>(null);
  const [audioChunks, setAudioChunks] = useState<Blob[]>([]);
  const [recordingTime, setRecordingTime] = useState<number>(0);
  const [microphoneSupported, setMicrophoneSupported] = useState<boolean>(true);
  const [voiceStatus, setVoiceStatus] = useState<string>('Ready to listen...');
  
  // Voice Activity Detection
  const [audioContext, setAudioContext] = useState<AudioContext | null>(null);
  const [analyser, setAnalyser] = useState<AnalyserNode | null>(null);
  const [silenceTimer, setSilenceTimer] = useState<number | null>(null);
  const [voiceDetected, setVoiceDetected] = useState<boolean>(false);
  
  // Personality states
  const [currentPersonality, setCurrentPersonality] = useState<string>('friendly');
  const [personalities, setPersonalities] = useState<PersonalityMap>({});
  const [showPersonalityDropdown, setShowPersonalityDropdown] = useState<boolean>(false);
  const [personalityDropdownPosition, setPersonalityDropdownPosition] = useState<{top: number, left: number}>({top: 0, left: 0});
  
  // Voice states
  const [currentVoice, setCurrentVoice] = useState<string>('nova');
  const [voices, setVoices] = useState<VoiceMap>({});
  const [showVoiceDropdown, setShowVoiceDropdown] = useState<boolean>(false);
  const [voiceDropdownPosition, setVoiceDropdownPosition] = useState<{top: number, left: number}>({top: 0, left: 0});
  
  // Refs
  const personalityButtonRef = useRef<HTMLButtonElement | null>(null);
  const voiceButtonRef = useRef<HTMLButtonElement | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const messagesEndRef = useRef<HTMLDivElement | null>(null);
  const recordingIntervalRef = useRef<number | null>(null);
  const vadIntervalRef = useRef<number | null>(null);
  const sourceRef = useRef<MediaStreamAudioSourceNode | null>(null);

  // Voice Activity Detection Settings
  const SILENCE_THRESHOLD = -50; // dB threshold for silence detection
  const SILENCE_DURATION = 1500; // milliseconds of silence before auto-stop
  const MIN_RECORDING_TIME = 500; // minimum recording time in milliseconds
  const MAX_RECORDING_TIME = 30000; // maximum recording time in milliseconds

  // Auto-scroll to bottom of messages
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  // Apply dark mode class to document
  useEffect(() => {
    if (darkMode) {
      document.documentElement.classList.add('dark-mode');
    } else {
      document.documentElement.classList.remove('dark-mode');
    }
  }, [darkMode]);

  // Check microphone support on mount
  useEffect(() => {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      setMicrophoneSupported(false);
      console.warn('Microphone not supported in this browser');
    }
  }, []);

  // Load personalities and voices on component mount
  useEffect(() => {
    loadPersonalities();
    loadVoices();
  }, []);

  // Close dropdowns when clicking outside
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (personalityButtonRef.current && !personalityButtonRef.current.contains(event.target as Node)) {
        const personalityDropdown = document.querySelector('.personality-dropdown');
        if (personalityDropdown && !personalityDropdown.contains(event.target as Node)) {
          setShowPersonalityDropdown(false);
        }
      }
      
      if (voiceButtonRef.current && !voiceButtonRef.current.contains(event.target as Node)) {
        const voiceDropdown = document.querySelector('.voice-dropdown');
        if (voiceDropdown && !voiceDropdown.contains(event.target as Node)) {
          setShowVoiceDropdown(false);
        }
      }
    };

    if (showPersonalityDropdown || showVoiceDropdown) {
      document.addEventListener('mousedown', handleClickOutside);
    }

    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
    };
  }, [showPersonalityDropdown, showVoiceDropdown]);

  // Recording timer effect
  useEffect(() => {
    if (isRecording) {
      recordingIntervalRef.current = setInterval(() => {
        setRecordingTime(prev => {
          const newTime = prev + 1;
          if (newTime >= MAX_RECORDING_TIME / 1000) {
            stopRecording();
            return prev;
          }
          return newTime;
        });
      }, 1000);
    } else {
      if (recordingIntervalRef.current) {
        clearInterval(recordingIntervalRef.current);
      }
      setRecordingTime(0);
    }

    return () => {
      if (recordingIntervalRef.current) {
        clearInterval(recordingIntervalRef.current);
      }
    };
  }, [isRecording]);

  // Cleanup effect
  useEffect(() => {
    return () => {
      if (vadIntervalRef.current) {
        clearInterval(vadIntervalRef.current);
      }
      if (silenceTimer) {
        clearTimeout(silenceTimer);
      }
      if (audioContext) {
        audioContext.close();
      }
    };
  }, []);

  const loadPersonalities = async () => {
    try {
      const response = await axios.get<PersonalitiesResponse>('/api/personalities');
      setPersonalities(response.data.personalities);
      setCurrentPersonality(response.data.current);
    } catch (error) {
      console.error('Error loading personalities:', error);
    }
  };

  const loadVoices = async () => {
    try {
      const response = await axios.get<VoicesResponse>('/api/voices');
      setVoices(response.data.voices);
      setCurrentVoice(response.data.current);
    } catch (error) {
      console.error('Error loading voices:', error);
    }
  };

  const togglePersonalityDropdown = () => {
    if (!showPersonalityDropdown && personalityButtonRef.current) {
      const rect = personalityButtonRef.current.getBoundingClientRect();
      setPersonalityDropdownPosition({
        top: rect.bottom + 8,
        left: rect.left
      });
    }
    setShowPersonalityDropdown(!showPersonalityDropdown);
    setShowVoiceDropdown(false);
  };

  const toggleVoiceDropdown = () => {
    if (!showVoiceDropdown && voiceButtonRef.current) {
      const rect = voiceButtonRef.current.getBoundingClientRect();
      setVoiceDropdownPosition({
        top: rect.bottom + 8,
        left: rect.left
      });
    }
    setShowVoiceDropdown(!showVoiceDropdown);
    setShowPersonalityDropdown(false);
  };

  const changePersonality = async (personalityType: string) => {
    try {
      await axios.post('/api/personality', { personality: personalityType });
      setCurrentPersonality(personalityType);
      setShowPersonalityDropdown(false);
      
      const systemMessage: Message = {
        text: `🎭 Personality changed to: ${personalities[personalityType]?.name || personalityType}`,
        sender: 'bot'
      };
      setMessages(prevMessages => [...prevMessages, systemMessage]);
    } catch (error) {
      console.error('Error changing personality:', error);
    }
  };

  const changeVoice = async (voiceType: string) => {
    try {
      await axios.post('/api/voice', { voice: voiceType });
      setCurrentVoice(voiceType);
      setShowVoiceDropdown(false);
      
      const systemMessage: Message = {
        text: `🔊 Voice changed to: ${voices[voiceType]?.name || voiceType}`,
        sender: 'bot'
      };
      setMessages(prevMessages => [...prevMessages, systemMessage]);
    } catch (error) {
      console.error('Error changing voice:', error);
    }
  };

  const toggleDarkMode = () => {
    setDarkMode(!darkMode);
  };

  // Voice Activity Detection
  const analyzeAudioLevel = () => {
    if (!analyser) return;

    const bufferLength = analyser.frequencyBinCount;
    const dataArray = new Uint8Array(bufferLength);
    analyser.getByteFrequencyData(dataArray);

    // Calculate average volume
    let sum = 0;
    for (let i = 0; i < bufferLength; i++) {
      sum += dataArray[i];
    }
    const average = sum / bufferLength;
    
    // Convert to decibels
    const db = 20 * Math.log10(average / 255);
    const isSpeaking = db > SILENCE_THRESHOLD;

    if (isSpeaking) {
      if (!voiceDetected) {
        setVoiceDetected(true);
        setVoiceStatus('🎤 Listening...');
      }
      
      // Clear silence timer if voice detected
      if (silenceTimer) {
        clearTimeout(silenceTimer);
        setSilenceTimer(null);
      }
    } else {
      if (voiceDetected && !silenceTimer) {
        setVoiceStatus('Detecting silence...');
        // Start silence timer
        const timer = setTimeout(() => {
          if (recordingTime >= MIN_RECORDING_TIME / 1000) {
            stopRecording();
          }
        }, SILENCE_DURATION);
        setSilenceTimer(timer);
      }
    }
  };

  const startVoiceActivityDetection = (stream: MediaStream) => {
    try {
      const context = new (window.AudioContext || (window as any).webkitAudioContext)();
      const source = context.createMediaStreamSource(stream);
      const analyserNode = context.createAnalyser();
      
      analyserNode.fftSize = 256;
      analyserNode.smoothingTimeConstant = 0.8;
      source.connect(analyserNode);
      
      setAudioContext(context);
      setAnalyser(analyserNode);
      sourceRef.current = source;
      
      // Start analyzing audio levels
      vadIntervalRef.current = setInterval(analyzeAudioLevel, 100);
      
    } catch (error) {
      console.error('Error setting up voice activity detection:', error);
    }
  };

  const stopVoiceActivityDetection = () => {
    if (vadIntervalRef.current) {
      clearInterval(vadIntervalRef.current);
      vadIntervalRef.current = null;
    }
    
    if (silenceTimer) {
      clearTimeout(silenceTimer);
      setSilenceTimer(null);
    }
    
    if (sourceRef.current) {
      sourceRef.current.disconnect();
      sourceRef.current = null;
    }
    
    if (audioContext) {
      audioContext.close();
      setAudioContext(null);
    }
    
    setAnalyser(null);
    setVoiceDetected(false);
  };

  // Voice recording functions
  const startRecording = async () => {
    if (!microphoneSupported) {
      alert('Microphone not supported in this browser');
      return;
    }

    try {
      setVoiceStatus('Requesting microphone access...');
      
      const stream = await navigator.mediaDevices.getUserMedia({ 
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
          sampleRate: 44100,
        } 
      });
      
      const recorder = new MediaRecorder(stream, {
        mimeType: MediaRecorder.isTypeSupported('audio/webm') ? 'audio/webm' : 'audio/mp4'
      });
      
      const chunks: Blob[] = [];
      
      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) {
          chunks.push(event.data);
        }
      };
      
      recorder.onstop = async () => {
        const audioBlob = new Blob(chunks, { type: recorder.mimeType });
        await sendVoiceMessage(audioBlob);
        
        // Stop all audio tracks
        stream.getTracks().forEach(track => track.stop());
        setAudioChunks([]);
        stopVoiceActivityDetection();
      };
      
      recorder.start();
      setMediaRecorder(recorder);
      setIsRecording(true);
      setIsListening(true);
      setAudioChunks(chunks);
      setVoiceStatus('Start speaking...');
      
      // Start voice activity detection
      startVoiceActivityDetection(stream);
      
    } catch (error) {
      console.error('Error starting recording:', error);
      setVoiceStatus('Microphone access denied');
      alert('Could not access microphone. Please ensure you have granted microphone permissions.');
    }
  };

  const stopRecording = () => {
    if (mediaRecorder && isRecording) {
      setVoiceStatus('Processing speech...');
      mediaRecorder.stop();
      setIsRecording(false);
      setIsListening(false);
      stopVoiceActivityDetection();
    }
  };

  const sendVoiceMessage = async (audioBlob: Blob) => {
    setIsProcessingVoice(true);
    
    try {
      const formData = new FormData();
      formData.append('audio', audioBlob, 'recording.webm');
      
      console.log('🎤 Sending voice message to backend...');
      
      const response = await axios.post<ApiResponse>('/api/voice-chat', formData, {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
        timeout: 30000, // 30 second timeout for voice processing
      });
      
      console.log('🔍 Full Voice response received:', response.data);
      console.log('🔍 Response keys:', Object.keys(response.data));
      
      // Check if transcribed_text exists in the response
      if ('transcribed_text' in response.data) {
        console.log('✅ transcribed_text found:', response.data.transcribed_text);
      } else {
        console.log('❌ transcribed_text NOT found in response');
        console.log('🔍 Available fields:', Object.keys(response.data));
      }
      
      // Extract user's transcribed text with multiple fallback strategies
      let userTranscribedText = "";
      
      if (response.data.transcribed_text) {
        userTranscribedText = response.data.transcribed_text;
        console.log('✅ Using transcribed_text from response');
      } else if (response.data.user_text) {
        // Alternative field name that might be used
        userTranscribedText = response.data.user_text;
        console.log('✅ Using user_text from response');
      } else {
        userTranscribedText = "🎤 [Transcription not available]";
        console.log('❌ No transcribed text found, using fallback');
      }
      
      console.log('📝 Final transcribed text:', userTranscribedText);
      console.log('🤖 Bot response text:', response.data.text);
      
      // Add transcribed user message (what the user actually said)
      const userMessage: Message = {
        text: userTranscribedText,
        sender: 'user'
      };
      
      console.log('➕ Adding user message to chat:', userMessage);
      setMessages(prevMessages => [...prevMessages, userMessage]);
      
      // Add bot response (AI's reply)
      const botMessage: Message = {
        text: response.data.text,
        sender: 'bot',
        audio: response.data.audio || undefined
      };
      
      console.log('➕ Adding bot message to chat:', botMessage);
      setMessages(prevMessages => [...prevMessages, botMessage]);
      
      // Play audio response if available
      if (botMessage.audio && audioRef.current) {
        console.log('🔊 Playing audio response');
        audioRef.current.src = botMessage.audio;
        audioRef.current.play();
        setSpeaking(true);
      } else {
        console.log('🔇 No audio to play');
      }
      
      setVoiceStatus('Ready to listen...');
      
    } catch (error: any) {
      console.error('❌ Error processing voice:', error);
      console.error('❌ Error details:', {
        message: error.message,
        status: error.response?.status,
        data: error.response?.data
      });
      
      let errorMessage = 'Sorry, I had trouble processing your voice message.';
      
      if (error.code === 'ECONNABORTED') {
        errorMessage = 'Voice processing timed out. Please try a shorter message.';
      } else if (error.response?.status === 413) {
        errorMessage = 'Audio file too large. Please try a shorter recording.';
      }
      
      setMessages(prevMessages => [
        ...prevMessages,
        { text: `🎤 [Error processing voice]`, sender: 'user' },
        { text: errorMessage, sender: 'bot' }
      ]);
      
      setVoiceStatus('Error - Ready to try again...');
    } finally {
      setIsProcessingVoice(false);
    }
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!input.trim()) return;
    
    const userMessage: Message = { text: input, sender: 'user' };
    setMessages(prevMessages => [...prevMessages, userMessage]);
    setInput('');
    setLoading(true);
    
    try {
      const response = await axios.post<ApiResponse>('/api/chat', {
        message: userMessage.text
      });
      
      const botMessage: Message = {
        text: response.data.text,
        sender: 'bot',
        audio: response.data.audio || undefined
      };
      setMessages(prevMessages => [...prevMessages, botMessage]);
      
      if (botMessage.audio && audioRef.current) {
        audioRef.current.src = botMessage.audio;
        audioRef.current.play();
        setSpeaking(true);
      }
    } catch (error: unknown) {
      console.error('Error:', error);
      setMessages(prevMessages => [
        ...prevMessages,
        { text: 'Sorry, I encountered an error. Please try again.', sender: 'bot' }
      ]);
    } finally {
      setLoading(false);
    }
  };

  const resetConversation = async () => {
    try {
      await axios.post('/api/reset');
      setMessages([]);
    } catch (error) {
      console.error('Error resetting conversation:', error);
    }
  };

  const getPersonalityEmoji = (personality: string) => {
    const emojiMap: { [key: string]: string } = {
      friendly: '😊',
      professional: '💼',
      sarcastic: '😏',
      energetic: '⚡',
      mysterious: '🔮',
      trump_style: '🇺🇸'
    };
    return emojiMap[personality] || '🤖';
  };

  const getVoiceIcon = (voice: string) => {
    const iconMap: { [key: string]: string } = {
      alloy: '🎭',
      echo: '🎵',
      fable: '📚',
      onyx: '💎',
      nova: '⭐',
      shimmer: '✨'
    };
    return iconMap[voice] || '🔊';
  };

  const getPersonalityColor = (personality: string) => {
    const colorMap: { [key: string]: string } = {
      friendly: '#10B981',
      professional: '#3B82F6',
      sarcastic: '#F59E0B',
      energetic: '#EF4444',
      mysterious: '#8B5CF6',
      trump_style: '#DC2626'
    };
    return colorMap[personality] || '#6B7280';
  };

  const getVoiceColor = (voice: string) => {
    const colorMap: { [key: string]: string } = {
      alloy: '#6B7280',
      echo: '#3B82F6',
      fable: '#F59E0B',
      onyx: '#1F2937',
      nova: '#10B981',
      shimmer: '#EC4899'
    };
    return colorMap[voice] || '#10B981';
  };

  const formatRecordingTime = (seconds: number) => {
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins}:${secs.toString().padStart(2, '0')}`;
  };

  return (
    <div className="App">
      <header className="App-header">
        <h1>Virtual Anchor Chatbot</h1>
        <div className="header-controls">
          <div className="personality-selector">
            <button 
              ref={personalityButtonRef}
              onClick={togglePersonalityDropdown}
              className="personality-button"
              style={{ borderColor: getPersonalityColor(currentPersonality) }}
            >
              <span className="personality-emoji">{getPersonalityEmoji(currentPersonality)}</span>
              <span className="personality-name">{personalities[currentPersonality]?.name || currentPersonality}</span>
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <polyline points="6,9 12,15 18,9"/>
              </svg>
            </button>
          </div>

          <div className="voice-selector">
            <button 
              ref={voiceButtonRef}
              onClick={toggleVoiceDropdown}
              className="voice-button"
              style={{ borderColor: getVoiceColor(currentVoice) }}
            >
              <span className="voice-icon">{getVoiceIcon(currentVoice)}</span>
              <span className="voice-name">{voices[currentVoice]?.name || currentVoice}</span>
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <polyline points="6,9 12,15 18,9"/>
              </svg>
            </button>
          </div>

          <button onClick={toggleDarkMode} className="dark-mode-toggle">
            {darkMode ? (
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <circle cx="12" cy="12" r="5"/>
                <path d="M12 1v2M12 21v2M4.22 4.22l1.42 1.42M18.36 18.36l1.42 1.42M1 12h2M21 12h2M4.22 19.78l1.42-1.42M18.36 5.64l1.42-1.42"/>
              </svg>
            ) : (
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>
              </svg>
            )}
            <span>{darkMode ? 'Light' : 'Dark'}</span>
          </button>
          
          <button onClick={resetConversation} className="reset-button">
            Reset Conversation
          </button>
        </div>
      </header>

      {/* Personality Dropdown */}
      {showPersonalityDropdown && (
        <div 
          className="personality-dropdown"
          style={{
            position: 'fixed',
            top: `${personalityDropdownPosition.top}px`,
            left: `${personalityDropdownPosition.left}px`,
            zIndex: 9999
          }}
        >
          {Object.entries(personalities).map(([key, personalityInfo]) => (
            <button
              key={key}
              onClick={() => changePersonality(key)}
              className={`personality-option ${key === currentPersonality ? 'active' : ''}`}
            >
              <span className="personality-emoji">{getPersonalityEmoji(key)}</span>
              <div className="personality-info">
                <div className="personality-name">{personalityInfo.name}</div>
                <div className="personality-description">{personalityInfo.description}</div>
              </div>
            </button>
          ))}
        </div>
      )}

      {/* Voice Dropdown */}
      {showVoiceDropdown && (
        <div 
          className="voice-dropdown"
          style={{
            position: 'fixed',
            top: `${voiceDropdownPosition.top}px`,
            left: `${voiceDropdownPosition.left}px`,
            zIndex: 9999
          }}
        >
          {Object.entries(voices).map(([key, voiceInfo]) => (
            <button
              key={key}
              onClick={() => changeVoice(key)}
              className={`voice-option ${key === currentVoice ? 'active' : ''}`}
            >
              <span className="voice-icon">{getVoiceIcon(key)}</span>
              <div className="voice-info">
                <div className="voice-name">{voiceInfo.name}</div>
                <div className="voice-description">{voiceInfo.description}</div>
                <div className="voice-gender">{voiceInfo.gender}</div>
              </div>
            </button>
          ))}
        </div>
      )}

      <div className="chat-container">
        <div className="avatar-container">
          <div className="avatar">
            <svg width="200" height="200" viewBox="0 0 200 200">
              <circle cx="100" cy="100" r="90" fill="#f2c07b" />
              <circle cx="70" cy="80" r="10" fill="#333" />
              <circle cx="130" cy="80" r="10" fill="#333" />
              {speaking ? (
                <ellipse cx="100" cy="140" rx="25" ry="15" fill="#333" />
              ) : (
                <rect x="75" y="135" width="50" height="5" fill="#333" />
              )}
            </svg>
          </div>

          {/* Voice Status Display - Only show when recording or processing */}
          {(isListening || isProcessingVoice) && (
            <div className="voice-status">
              <div className="voice-status-text">{voiceStatus}</div>
              {isRecording && (
                <div className="voice-status-timer">{formatRecordingTime(recordingTime)}</div>
              )}
            </div>
          )}
        </div>
        
        <div className="messages-container">
          {messages.map((message, index) => (
            <div key={index} className={`message ${message.sender}`}>
              <div className="message-content">
                <p>{message.text}</p>
              </div>
            </div>
          ))}
          {loading && (
            <div className="message bot">
              <div className="message-content">
                <p>Thinking...</p>
              </div>
            </div>
          )}
          {isProcessingVoice && (
            <div className="message bot">
              <div className="message-content">
                <p>🎤 Processing your voice message...</p>
              </div>
            </div>
          )}
          <div ref={messagesEndRef} />
        </div>
      </div>
      
      <form onSubmit={handleSubmit} className="input-form">
        <input
          type="text"
          value={input}
          onChange={e => setInput(e.target.value)}
          placeholder="Type your message or use voice..."
          disabled={loading || isRecording || isProcessingVoice}
        />
        
        {/* Smart Voice Input Button */}
        {microphoneSupported && (
          <button
            type="button"
            className={`voice-input-button ${isListening ? 'listening' : ''} ${isProcessingVoice ? 'processing' : ''} ${voiceDetected ? 'voice-detected' : ''}`}
            onClick={isRecording ? stopRecording : startRecording}
            disabled={loading || isProcessingVoice}
            aria-label={isRecording ? 'Stop recording' : 'Start voice recording'}
          >
            {isProcessingVoice ? (
              <div className="processing-spinner">
                <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <path d="M21 12c0 4.97-4.03 9-9 9s-9-4.03-9-9 4.03-9 9-9c1.66 0 3.22.45 4.56 1.23"/>
                  <animateTransform
                    attributeName="transform"
                    attributeType="XML"
                    type="rotate"
                    from="0 12 12"
                    to="360 12 12"
                    dur="1s"
                    repeatCount="indefinite"
                  />
                </svg>
              </div>
            ) : isListening ? (
              <div className="listening-indicator">
                <svg width="24" height="24" viewBox="0 0 24 24" fill="currentColor">
                  <path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z"/>
                  <path d="M19 10v2a7 7 0 0 1-14 0v-2"/>
                  <line x1="12" y1="19" x2="12" y2="23"/>
                  <line x1="8" y1="23" x2="16" y2="23"/>
                </svg>
                {voiceDetected && (
                  <div className="voice-waves">
                    <div className="wave"></div>
                    <div className="wave"></div>
                    <div className="wave"></div>
                  </div>
                )}
              </div>
            ) : (
              <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z"/>
                <path d="M19 10v2a7 7 0 0 1-14 0v-2"/>
                <line x1="12" y1="19" x2="12" y2="23"/>
                <line x1="8" y1="23" x2="16" y2="23"/>
              </svg>
            )}
          </button>
        )}
        
        <button type="submit" disabled={loading || isRecording || isProcessingVoice}>
          Send
        </button>
      </form>
      
      <audio
        ref={audioRef}
        onEnded={() => setSpeaking(false)}
        style={{ display: 'none' }}
      />
    </div>
  );
}

export default App;