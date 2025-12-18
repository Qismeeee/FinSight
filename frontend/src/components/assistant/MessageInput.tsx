import { useState, useRef, useEffect, KeyboardEvent } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Send, Loader2, Paperclip, Mic, X, FileText } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';
import { useSpeechRecognition } from '@/hooks/useSpeechRecognition';

const MAX_FILE_SIZE = 10 * 1024 * 1024; // 10MB
const ALLOWED_FILE_TYPES = [
  'application/pdf',
  'image/jpeg',
  'image/png',
  'text/csv',
  'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
  'application/vnd.ms-excel',
  'text/plain',
];
const ALLOWED_EXTENSIONS = ['.pdf', '.jpg', '.jpeg', '.png', '.csv', '.xlsx', '.xls', '.txt'];

interface MessageInputProps {
  value: string;
  onChange: (value: string) => void;
  onSend: (message: string, options?: { files?: File[] }) => void;
  isLoading?: boolean;
  disabled?: boolean;
  placeholder?: string;
  className?: string;
}

export function MessageInput({
  value,
  onChange,
  onSend,
  isLoading = false,
  disabled = false,
  placeholder = 'Nhập tin nhắn...',
  className,
}: MessageInputProps) {
  const [isFocused, setIsFocused] = useState(false);
  const [files, setFiles] = useState<File[]>([]);
  const [fileError, setFileError] = useState<string | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const speech = useSpeechRecognition();
  const valueBeforeSpeechRef = useRef<string>('');
  const prevIsListeningRef = useRef<boolean>(false);

  useEffect(() => {
    // Capture value only when starting to listen (transition from false to true)
    if (speech.isListening && !prevIsListeningRef.current) {
      valueBeforeSpeechRef.current = value;
    }
    // Reset when stopped listening
    if (!speech.isListening && prevIsListeningRef.current) {
      valueBeforeSpeechRef.current = '';
    }
    prevIsListeningRef.current = speech.isListening;
  }, [speech.isListening]);

  useEffect(() => {
    if (speech.transcript) {
      const prefix = valueBeforeSpeechRef.current ? valueBeforeSpeechRef.current + ' ' : '';
      onChange(prefix + speech.transcript);
    }
  }, [speech.transcript]);

  useEffect(() => {
    if (speech.error) {
      setFileError(speech.error);
      setTimeout(() => setFileError(null), 3000);
    }
  }, [speech.error]);

  const validateFile = (file: File): string | null => {
    if (file.size > MAX_FILE_SIZE) {
      return 'File quá lớn. Tối đa 10MB';
    }
    const ext = '.' + file.name.split('.').pop()?.toLowerCase();
    if (!ALLOWED_EXTENSIONS.includes(ext) && !ALLOWED_FILE_TYPES.includes(file.type)) {
      return 'Định dạng không hỗ trợ. Cho phép: PDF, JPG, PNG, CSV, Excel, TXT';
    }
    return null;
  };

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const selectedFiles = Array.from(e.target.files || []);
    if (selectedFiles.length === 0) return;

    const file = selectedFiles[0];
    const error = validateFile(file);
    if (error) {
      setFileError(error);
      setTimeout(() => setFileError(null), 3000);
      return;
    }

    setFiles([file]);
    setFileError(null);
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  const removeFile = () => {
    setFiles([]);
  };

  const handleKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const handleSend = () => {
    if ((!value.trim() && files.length === 0) || isLoading || disabled) return;
    if (value.length > 5000) {
      setFileError('Tin nhắn quá dài. Tối đa 5000 ký tự');
      setTimeout(() => setFileError(null), 3000);
      return;
    }
    
    if (files.length > 0) {
      onSend(value, { files });
    } else {
      onSend(value);
    }
    
    onChange('');
    setFiles([]);
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
    }
  };

  const handleInput = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    onChange(e.target.value);
    e.target.style.height = 'auto';
    e.target.style.height = `${Math.min(e.target.scrollHeight, 200)}px`;
  };

  const handleMicClick = () => {
    if (speech.isListening) {
      speech.stop();
    } else {
      speech.reset();
      speech.start();
    }
  };

  const formatFileSize = (bytes: number): string => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  return (
    <div className={cn('relative', className)}>
      <input
        ref={fileInputRef}
        type="file"
        accept={ALLOWED_EXTENSIONS.join(',')}
        onChange={handleFileSelect}
        className="hidden"
      />

      <AnimatePresence>
        {fileError && (
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 10 }}
            className="absolute -top-12 left-0 right-0 flex justify-center"
          >
            <div className="px-4 py-2 rounded-lg bg-destructive/90 text-destructive-foreground text-sm backdrop-blur-sm">
              {fileError}
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      <AnimatePresence>
        {files.length > 0 && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: 'auto' }}
            exit={{ opacity: 0, height: 0 }}
            className="mb-2"
          >
            <div className="flex flex-wrap gap-2">
              {files.map((file, index) => (
                <motion.div
                  key={index}
                  initial={{ scale: 0.8, opacity: 0 }}
                  animate={{ scale: 1, opacity: 1 }}
                  exit={{ scale: 0.8, opacity: 0 }}
                  className={cn(
                    'inline-flex items-center gap-2 px-3 py-1.5 rounded-lg',
                    'bg-primary/10 border border-primary/20',
                    'text-sm text-foreground'
                  )}
                >
                  <FileText className="w-4 h-4 text-primary" />
                  <span className="max-w-[150px] truncate">{file.name}</span>
                  <span className="text-xs text-muted-foreground">
                    ({formatFileSize(file.size)})
                  </span>
                  <button
                    onClick={removeFile}
                    className="ml-1 p-0.5 rounded-full hover:bg-destructive/20 transition-colors"
                    title="Xóa file"
                  >
                    <X className="w-3.5 h-3.5 text-muted-foreground hover:text-destructive" />
                  </button>
                </motion.div>
              ))}
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      <motion.div
        animate={{
          y: isFocused ? -2 : 0,
        }}
        transition={{ type: 'spring', stiffness: 300, damping: 25 }}
        className={cn(
          'relative flex items-end gap-2 p-2.5 sm:p-3',
          'chat-input-glass',
          isFocused && 'border-primary/50'
        )}
      >
        <motion.button
          whileTap={{ scale: 0.95 }}
          onClick={() => fileInputRef.current?.click()}
          disabled={disabled || isLoading}
          className={cn(
            'flex-shrink-0 h-10 w-10 rounded-xl',
            'flex items-center justify-center',
            'backdrop-blur-xl bg-white/5 hover:bg-white/10',
            'border border-white/10',
            'text-muted-foreground hover:text-foreground',
            'transition-all duration-200',
            'disabled:opacity-50 disabled:cursor-not-allowed'
          )}
          title="Đính kèm file"
        >
          <Paperclip className="w-5 h-5" />
        </motion.button>

        <div className="flex-1 relative">
          <textarea
            ref={textareaRef}
            value={value}
            onChange={handleInput}
            onKeyDown={handleKeyDown}
            onFocus={() => setIsFocused(true)}
            onBlur={() => setIsFocused(false)}
            placeholder={placeholder}
            disabled={disabled || isLoading}
            rows={1}
            className={cn(
              'w-full resize-none bg-transparent',
              'text-sm text-foreground',
              'placeholder:text-muted-foreground/60',
              'focus:outline-none',
              'max-h-[200px]',
              'scrollbar-thin scrollbar-thumb-muted-foreground/30',
              'disabled:opacity-50 disabled:cursor-not-allowed',
              'py-2'
            )}
            style={{
              lineHeight: '1.6',
            }}
          />

          <AnimatePresence>
            {value.length > 4000 && (
              <motion.div
                initial={{ opacity: 0, y: 5 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: 5 }}
                className="absolute -top-6 right-0"
              >
                <span
                  className={cn(
                    'text-xs font-medium',
                    value.length > 5000
                      ? 'text-destructive'
                      : 'text-yellow-500'
                  )}
                >
                  {value.length} / 5000
                </span>
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        {speech.isSupported && (
          <motion.button
            whileTap={{ scale: 0.95 }}
            onClick={handleMicClick}
            disabled={disabled || isLoading}
            className={cn(
              'flex-shrink-0 h-10 w-10 rounded-xl',
              'flex items-center justify-center',
              'backdrop-blur-xl border border-white/10',
              'transition-all duration-200',
              'disabled:opacity-50 disabled:cursor-not-allowed',
              speech.isListening
                ? 'bg-red-500/20 hover:bg-red-500/30 text-red-500 border-red-500/30'
                : 'bg-white/5 hover:bg-white/10 text-muted-foreground hover:text-foreground'
            )}
            title={speech.isListening ? 'Dừng ghi âm' : 'Nhập bằng giọng nói'}
          >
            <Mic className={cn('w-5 h-5', speech.isListening && 'animate-pulse')} />
          </motion.button>
        )}

        <AnimatePresence mode="wait">
          {isLoading ? (
            <motion.div
              key="loading"
              initial={{ scale: 0, rotate: -180 }}
              animate={{ scale: 1, rotate: 0 }}
              exit={{ scale: 0, rotate: 180 }}
              transition={{ type: 'spring', stiffness: 300, damping: 20 }}
              className="flex-shrink-0"
            >
              <Button
                size="icon"
                disabled
                className={cn(
                  'h-10 w-10 rounded-xl',
                  'bg-primary/80 hover:bg-primary/80',
                  'text-primary-foreground'
                )}
              >
                <Loader2 className="w-5 h-5 animate-spin" />
              </Button>
            </motion.div>
          ) : (
            <motion.div
              key="send"
              initial={{ scale: 0 }}
              animate={{ scale: 1 }}
              exit={{ scale: 0 }}
              transition={{ type: 'spring', stiffness: 400, damping: 20 }}
              className="flex-shrink-0"
            >
              <Button
                size="icon"
                onClick={handleSend}
                disabled={(!value.trim() && files.length === 0) || disabled}
                className={cn(
                  'h-10 w-10',
                  'chat-send-btn',
                  'text-primary-foreground',
                  (!value.trim() && files.length === 0) && 'opacity-50'
                )}
                title="Gửi tin nhắn (Enter)"
              >
                <Send className="w-5 h-5" />
              </Button>
            </motion.div>
          )}
        </AnimatePresence>
      </motion.div>

      <AnimatePresence>
        {isFocused && !isLoading && (
          <motion.div
            initial={{ opacity: 0, y: -5 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -5 }}
            className="absolute -bottom-7 left-0 right-0 flex items-center justify-center px-1"
          >
            <p className="text-[11px] text-muted-foreground/70 flex items-center gap-2">
              <kbd className="px-1.5 py-0.5 text-[10px] font-mono bg-muted/80 rounded border border-border/60">
                Enter
              </kbd>
              <span>gửi</span>
              <span className="text-border">•</span>
              <kbd className="px-1.5 py-0.5 text-[10px] font-mono bg-muted/80 rounded border border-border/60">
                Shift + Enter
              </kbd>
              <span>xuống dòng</span>
            </p>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
