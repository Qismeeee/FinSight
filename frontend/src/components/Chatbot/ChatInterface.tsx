/**
 * ChatInterface Component - Main Chatbot UI
 * Complete interface with all features: citations, personalization, PDF upload, streaming
 */
import React, { useState, useRef, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Send,
  Loader2,
  Upload,
  Settings,
  X,
  FileText,
  AlertCircle,
} from 'lucide-react';
import { ChatMessage, Message, Citation } from './ChatMessage';
import { UserContextPanel } from './UserContextPanel';
import { DocumentUploadModal } from './DocumentUploadModal';
import { useChatStore } from '../../stores/chatStore';
import { cn } from '../../lib/utils';
import toast from 'react-hot-toast';

export const ChatInterface: React.FC = () => {
  const {
    messages,
    isLoading,
    sessionId,
    sendMessage,
    sendStreamingMessage,
    addMessage,
  } = useChatStore();

  const [inputValue, setInputValue] = useState('');
  const [showContextPanel, setShowContextPanel] = useState(false);
  const [showUploadModal, setShowUploadModal] = useState(false);
  const [isStreaming, setIsStreaming] = useState(false);

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  // Auto-scroll to bottom when new messages arrive
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  // Auto-focus input on mount
  useEffect(() => {
    inputRef.current?.focus();
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    if (!inputValue.trim() || isLoading || isStreaming) return;

    const userMessage = inputValue.trim();
    setInputValue('');

    // Add user message immediately
    addMessage({
      id: Date.now().toString(),
      role: 'user',
      content: userMessage,
      timestamp: new Date(),
    });

    try {
      // Use streaming for better UX
      setIsStreaming(true);

      let streamedContent = '';
      let citations: Citation[] = [];
      let relatedTopics: string[] = [];
      let streamSessionId = sessionId;

      await sendStreamingMessage(
        userMessage,
        (chunk) => {
          // Handle different chunk types
          if (chunk.type === 'answer_chunk') {
            streamedContent += chunk.content;

            // Update or create streaming message
            const existingStreamMsg = messages.find(
              (m) => m.id === 'streaming-message'
            );

            if (existingStreamMsg) {
              // Update existing
              existingStreamMsg.content = streamedContent;
            } else {
              // Create new
              addMessage({
                id: 'streaming-message',
                role: 'assistant',
                content: streamedContent,
                timestamp: new Date(),
              });
            }
          } else if (chunk.type === 'citations') {
            citations = chunk.content;
          } else if (chunk.type === 'related_topics') {
            relatedTopics = chunk.content;
          } else if (chunk.type === 'session_id') {
            streamSessionId = chunk.content;
          }
        }
      );

      // Replace streaming message with final message
      const finalMessage: Message = {
        id: Date.now().toString(),
        role: 'assistant',
        content: streamedContent,
        citations,
        related_topics: relatedTopics,
        timestamp: new Date(),
      };

      // Remove streaming placeholder and add final message
      const filteredMessages = messages.filter((m) => m.id !== 'streaming-message');
      // Update store with final message

      setIsStreaming(false);

      toast.success('Response received!');
    } catch (error) {
      console.error('Error sending message:', error);
      toast.error('Failed to send message. Please try again.');
      setIsStreaming(false);

      // Add error message
      addMessage({
        id: Date.now().toString(),
        role: 'assistant',
        content:
          "I'm sorry, I encountered an error processing your request. Please try again.",
        timestamp: new Date(),
      });
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e as any);
    }
  };

  const suggestedQuestions = [
    "What's the difference between a Roth IRA and traditional IRA?",
    'How much should I save for retirement?',
    'What is diversification in investing?',
    'How can I improve my credit score?',
  ];

  const handleSuggestedQuestion = (question: string) => {
    setInputValue(question);
    inputRef.current?.focus();
  };

  return (
    <div className="flex flex-col h-screen bg-white">
      {/* Header */}
      <div className="flex-shrink-0 border-b border-gray-200 bg-white px-6 py-4">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold text-gray-900">
              FinSight AI Assistant
            </h1>
            <p className="text-sm text-gray-500">
              Ask questions about personal finance and investing
            </p>
          </div>

          <div className="flex items-center gap-2">
            {/* Upload PDF Button */}
            <button
              onClick={() => setShowUploadModal(true)}
              className={cn(
                'inline-flex items-center gap-2 px-4 py-2 rounded-lg',
                'bg-blue-50 text-blue-700 hover:bg-blue-100',
                'transition-colors focus:outline-none focus:ring-2 focus:ring-blue-500'
              )}
            >
              <Upload className="w-4 h-4" />
              <span className="font-medium">Upload PDF</span>
            </button>

            {/* User Context Button */}
            <button
              onClick={() => setShowContextPanel(!showContextPanel)}
              className={cn(
                'inline-flex items-center gap-2 px-4 py-2 rounded-lg',
                'transition-colors focus:outline-none focus:ring-2 focus:ring-purple-500',
                showContextPanel
                  ? 'bg-purple-600 text-white'
                  : 'bg-purple-50 text-purple-700 hover:bg-purple-100'
              )}
            >
              <Settings className="w-4 h-4" />
              <span className="font-medium">Personalize</span>
            </button>
          </div>
        </div>

        {/* Session Info */}
        {sessionId && (
          <div className="mt-2 text-xs text-gray-400">
            Session: {sessionId.slice(0, 8)}...
          </div>
        )}
      </div>

      <div className="flex flex-1 overflow-hidden">
        {/* Main Chat Area */}
        <div className="flex-1 flex flex-col">
          {/* Messages Area */}
          <div className="flex-1 overflow-y-auto">
            {messages.length === 0 ? (
              /* Welcome Screen */
              <div className="flex items-center justify-center h-full p-8">
                <div className="max-w-2xl w-full space-y-8">
                  <div className="text-center">
                    <h2 className="text-3xl font-bold text-gray-900 mb-4">
                      Welcome to FinSight AI
                    </h2>
                    <p className="text-lg text-gray-600 mb-8">
                      Get expert financial education with AI-powered answers and
                      verified citations
                    </p>
                  </div>

                  {/* Suggested Questions */}
                  <div>
                    <h3 className="text-sm font-semibold text-gray-700 mb-3">
                      Try asking:
                    </h3>
                    <div className="grid gap-3">
                      {suggestedQuestions.map((question, idx) => (
                        <motion.button
                          key={idx}
                          initial={{ opacity: 0, y: 20 }}
                          animate={{ opacity: 1, y: 0 }}
                          transition={{ delay: idx * 0.1 }}
                          onClick={() => handleSuggestedQuestion(question)}
                          className={cn(
                            'p-4 text-left rounded-lg border-2 border-gray-200',
                            'hover:border-blue-500 hover:bg-blue-50',
                            'transition-colors focus:outline-none focus:ring-2 focus:ring-blue-500'
                          )}
                        >
                          <p className="text-sm text-gray-700">{question}</p>
                        </motion.button>
                      ))}
                    </div>
                  </div>

                  {/* Features */}
                  <div className="grid grid-cols-3 gap-4 pt-8 border-t border-gray-200">
                    <div className="text-center">
                      <div className="inline-flex items-center justify-center w-12 h-12 bg-blue-100 rounded-full mb-2">
                        <FileText className="w-6 h-6 text-blue-600" />
                      </div>
                      <h4 className="font-semibold text-sm text-gray-900">
                        Verified Sources
                      </h4>
                      <p className="text-xs text-gray-500 mt-1">
                        Every answer includes citations
                      </p>
                    </div>

                    <div className="text-center">
                      <div className="inline-flex items-center justify-center w-12 h-12 bg-purple-100 rounded-full mb-2">
                        <Settings className="w-6 h-6 text-purple-600" />
                      </div>
                      <h4 className="font-semibold text-sm text-gray-900">
                        Personalized
                      </h4>
                      <p className="text-xs text-gray-500 mt-1">
                        Tailored to your financial profile
                      </p>
                    </div>

                    <div className="text-center">
                      <div className="inline-flex items-center justify-center w-12 h-12 bg-green-100 rounded-full mb-2">
                        <Upload className="w-6 h-6 text-green-600" />
                      </div>
                      <h4 className="font-semibold text-sm text-gray-900">
                        PDF Support
                      </h4>
                      <p className="text-xs text-gray-500 mt-1">
                        Ask questions about your documents
                      </p>
                    </div>
                  </div>
                </div>
              </div>
            ) : (
              /* Messages */
              <div className="divide-y divide-gray-200">
                {messages.map((message) => (
                  <ChatMessage
                    key={message.id}
                    message={message}
                    isStreaming={
                      message.id === 'streaming-message' && isStreaming
                    }
                  />
                ))}
                <div ref={messagesEndRef} />
              </div>
            )}
          </div>

          {/* Input Area */}
          <div className="flex-shrink-0 border-t border-gray-200 bg-white p-4">
            <form onSubmit={handleSubmit} className="max-w-4xl mx-auto">
              <div className="flex gap-3">
                <div className="flex-1 relative">
                  <textarea
                    ref={inputRef}
                    value={inputValue}
                    onChange={(e) => setInputValue(e.target.value)}
                    onKeyDown={handleKeyDown}
                    placeholder="Ask a financial question... (Shift+Enter for new line)"
                    rows={1}
                    className={cn(
                      'w-full px-4 py-3 pr-12 rounded-lg border-2 border-gray-300',
                      'focus:border-blue-500 focus:ring-2 focus:ring-blue-200',
                      'resize-none transition-all',
                      'disabled:bg-gray-50 disabled:text-gray-500'
                    )}
                    disabled={isLoading || isStreaming}
                    style={{
                      minHeight: '52px',
                      maxHeight: '200px',
                    }}
                  />

                  {/* Character Count */}
                  <div className="absolute bottom-2 right-2 text-xs text-gray-400">
                    {inputValue.length}/500
                  </div>
                </div>

                <button
                  type="submit"
                  disabled={!inputValue.trim() || isLoading || isStreaming}
                  className={cn(
                    'flex-shrink-0 inline-flex items-center justify-center',
                    'w-12 h-12 rounded-lg transition-colors',
                    'focus:outline-none focus:ring-2 focus:ring-blue-500',
                    inputValue.trim() && !isLoading && !isStreaming
                      ? 'bg-blue-600 text-white hover:bg-blue-700'
                      : 'bg-gray-200 text-gray-400 cursor-not-allowed'
                  )}
                >
                  {isLoading || isStreaming ? (
                    <Loader2 className="w-5 h-5 animate-spin" />
                  ) : (
                    <Send className="w-5 h-5" />
                  )}
                </button>
              </div>

              {/* Disclaimer */}
              <p className="text-xs text-gray-500 mt-2 text-center">
                AI-generated answers may contain errors. Always verify important
                financial decisions with a professional advisor.
              </p>
            </form>
          </div>
        </div>

        {/* User Context Sidebar */}
        <AnimatePresence>
          {showContextPanel && (
            <motion.div
              initial={{ width: 0, opacity: 0 }}
              animate={{ width: 320, opacity: 1 }}
              exit={{ width: 0, opacity: 0 }}
              transition={{ duration: 0.2 }}
              className="border-l border-gray-200 bg-gray-50 overflow-hidden"
            >
              <UserContextPanel onClose={() => setShowContextPanel(false)} />
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      {/* Modals */}
      {showUploadModal && (
        <DocumentUploadModal onClose={() => setShowUploadModal(false)} />
      )}
    </div>
  );
};
