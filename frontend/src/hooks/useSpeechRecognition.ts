import { useState, useRef, useEffect, useCallback } from 'react';

interface SpeechRecognitionHook {
  isSupported: boolean;
  isListening: boolean;
  transcript: string;
  error: string | null;
  start: () => void;
  stop: () => void;
  reset: () => void;
}

declare global {
  interface Window {
    SpeechRecognition: typeof SpeechRecognition;
    webkitSpeechRecognition: typeof SpeechRecognition;
  }
}

export function useSpeechRecognition(): SpeechRecognitionHook {
  const [isSupported, setIsSupported] = useState(false);
  const [isListening, setIsListening] = useState(false);
  const [transcript, setTranscript] = useState('');
  const [error, setError] = useState<string | null>(null);
  const recognitionRef = useRef<SpeechRecognition | null>(null);

  useEffect(() => {
    const SpeechRecognitionAPI = 
      globalThis.SpeechRecognition || globalThis.webkitSpeechRecognition;
    
    if (!SpeechRecognitionAPI) {
      setIsSupported(false);
      return;
    }

    setIsSupported(true);
    
    const recognition = new SpeechRecognitionAPI();
    recognition.lang = 'vi-VN';
    recognition.interimResults = true;
    recognition.continuous = false;
    recognition.maxAlternatives = 1;

    recognition.onresult = (event: SpeechRecognitionEvent) => {
      const results = Array.from(event.results);
      const text = results
        .map(result => result[0].transcript)
        .join('');
      setTranscript(text);
    };

    recognition.onerror = (event: SpeechRecognitionErrorEvent) => {
      console.error('Speech recognition error:', event.error);
      setIsListening(false);
      
      switch (event.error) {
        case 'not-allowed':
          setError('Vui lòng cho phép truy cập microphone trong cài đặt trình duyệt');
          break;
        case 'no-speech':
          setError('Không nhận được giọng nói. Vui lòng thử lại.');
          break;
        case 'network':
          setError('Lỗi kết nối mạng. Vui lòng kiểm tra kết nối internet.');
          break;
        case 'aborted':
          // User or system aborted, don't show error
          return;
        case 'audio-capture':
          setError('Không tìm thấy microphone. Vui lòng kiểm tra thiết bị.');
          break;
        case 'service-not-allowed':
          setError('Dịch vụ nhận dạng giọng nói không khả dụng. Vui lòng thử lại sau.');
          break;
        default:
          setError(`Lỗi nhận dạng giọng nói: ${event.error}`);
      }
    };

    recognition.onend = () => {
      setIsListening(false);
    };

    recognitionRef.current = recognition;

    return () => {
      recognition.abort();
    };
  }, []);

  const start = useCallback(async () => {
    if (!recognitionRef.current || isListening) return;
    
    setError(null);
    setTranscript('');
    
    // Request microphone permission first
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      // Permission granted, stop the stream and start recognition
      stream.getTracks().forEach(track => track.stop());
    } catch (permissionError) {
      console.error('Microphone permission denied:', permissionError);
      setError('Vui lòng cho phép truy cập microphone trong cài đặt trình duyệt');
      return;
    }
    
    setIsListening(true);
    
    try {
      recognitionRef.current.start();
    } catch (e: any) {
      console.error('Failed to start recognition:', e);
      setIsListening(false);
      
      // Handle specific errors
      if (e.name === 'NotAllowedError' || e.message?.includes('not-allowed')) {
        setError('Vui lòng cho phép truy cập microphone trong cài đặt trình duyệt');
      } else if (e.name === 'AbortError') {
        // Recognition already running, ignore
        return;
      } else {
        setError('Không thể khởi động nhận dạng giọng nói. Vui lòng thử lại.');
      }
    }
  }, [isListening]);

  const stop = useCallback(() => {
    if (!recognitionRef.current) return;
    recognitionRef.current.stop();
    setIsListening(false);
  }, []);

  const reset = useCallback(() => {
    setTranscript('');
    setError(null);
  }, []);

  return {
    isSupported,
    isListening,
    transcript,
    error,
    start,
    stop,
    reset,
  };
}
