/**
 * ChatMessage Component with Citation Display
 * FIXES: Missing citations in UI - proper citation rendering and expansion
 */
import React, { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import rehypeHighlight from 'rehype-highlight';
import { motion, AnimatePresence } from 'framer-motion';
import { ExternalLink, ChevronDown, ChevronUp, User, Bot, Calendar, Link as LinkIcon } from 'lucide-react';
import { cn } from '../../lib/utils';

export interface Citation {
  id: string;
  title: string;
  author: string | null;
  source: string;
  url: string | null;
  publication_date: string | null;
  relevance_score: number;
}

export interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  citations?: Citation[];
  confidence_score?: number;
  related_topics?: string[];
  timestamp: Date;
}

interface ChatMessageProps {
  message: Message;
  isStreaming?: boolean;
}

const CitationBadge: React.FC<{ citation: Citation; number: number }> = ({
  citation,
  number,
}) => {
  const [isExpanded, setIsExpanded] = useState(false);

  return (
    <motion.div
      className="border border-blue-200 rounded-lg overflow-hidden mb-2"
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: number * 0.1 }}
    >
      {/* Citation Header - Always Visible */}
      <button
        onClick={() => setIsExpanded(!isExpanded)}
        className={cn(
          "w-full flex items-start justify-between p-3 text-left",
          "hover:bg-blue-50 transition-colors",
          "focus:outline-none focus:ring-2 focus:ring-blue-300"
        )}
      >
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-1">
            <span className="flex-shrink-0 inline-flex items-center justify-center w-6 h-6 text-xs font-bold text-white bg-blue-600 rounded-full">
              {number}
            </span>
            <h4 className="font-semibold text-sm text-gray-900 truncate">
              {citation.title}
            </h4>
          </div>

          {citation.author && (
            <p className="text-xs text-gray-600 ml-8">
              by {citation.author}
            </p>
          )}

          <p className="text-xs text-gray-500 ml-8 mt-1">
            {citation.source}
          </p>

          {/* Relevance Score */}
          <div className="flex items-center gap-2 ml-8 mt-2">
            <div className="flex-1 h-1.5 bg-gray-200 rounded-full overflow-hidden">
              <div
                className="h-full bg-gradient-to-r from-yellow-400 to-green-500 rounded-full"
                style={{ width: `${citation.relevance_score * 100}%` }}
              />
            </div>
            <span className="text-xs text-gray-500 font-medium">
              {(citation.relevance_score * 100).toFixed(0)}% relevant
            </span>
          </div>
        </div>

        <div className="flex-shrink-0 ml-2">
          {isExpanded ? (
            <ChevronUp className="w-4 h-4 text-gray-400" />
          ) : (
            <ChevronDown className="w-4 h-4 text-gray-400" />
          )}
        </div>
      </button>

      {/* Citation Details - Expandable */}
      <AnimatePresence>
        {isExpanded && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.2 }}
            className="border-t border-blue-200 bg-blue-50/50"
          >
            <div className="p-3 space-y-2 text-sm">
              {citation.publication_date && (
                <div className="flex items-center gap-2 text-gray-600">
                  <Calendar className="w-4 h-4" />
                  <span>
                    Published: {new Date(citation.publication_date).toLocaleDateString()}
                  </span>
                </div>
              )}

              {citation.url && (
                <a
                  href={citation.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className={cn(
                    "inline-flex items-center gap-2 text-blue-600 hover:text-blue-700",
                    "hover:underline font-medium transition-colors"
                  )}
                >
                  <LinkIcon className="w-4 h-4" />
                  <span>View Source</span>
                  <ExternalLink className="w-3 h-3" />
                </a>
              )}

              <div className="pt-2 border-t border-blue-200">
                <p className="text-xs text-gray-500">
                  This source was used to generate the response above.
                </p>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.div>
  );
};

const RelatedTopicsBadge: React.FC<{ topics: string[] }> = ({ topics }) => {
  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      className="mt-4 p-3 bg-purple-50 border border-purple-200 rounded-lg"
    >
      <h4 className="text-sm font-semibold text-purple-900 mb-2">
        Related Topics to Explore
      </h4>
      <div className="flex flex-wrap gap-2">
        {topics.map((topic, idx) => (
          <span
            key={idx}
            className="inline-flex items-center px-2.5 py-1 bg-purple-100 text-purple-700 text-xs font-medium rounded-full hover:bg-purple-200 transition-colors cursor-pointer"
          >
            {topic}
          </span>
        ))}
      </div>
    </motion.div>
  );
};

export const ChatMessage: React.FC<ChatMessageProps> = ({
  message,
  isStreaming = false,
}) => {
  const isUser = message.role === 'user';

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3 }}
      className={cn(
        'flex gap-3 p-4',
        isUser ? 'bg-transparent' : 'bg-gray-50'
      )}
    >
      {/* Avatar */}
      <div
        className={cn(
          'flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center',
          isUser ? 'bg-blue-600' : 'bg-gradient-to-br from-purple-600 to-blue-600'
        )}
      >
        {isUser ? (
          <User className="w-5 h-5 text-white" />
        ) : (
          <Bot className="w-5 h-5 text-white" />
        )}
      </div>

      {/* Message Content */}
      <div className="flex-1 min-w-0 space-y-3">
        {/* Main Content */}
        <div className="prose prose-sm max-w-none">
          {isUser ? (
            <p className="text-gray-900 whitespace-pre-wrap">{message.content}</p>
          ) : (
            <div className="markdown-content">
              <ReactMarkdown
                remarkPlugins={[remarkGfm]}
                rehypePlugins={[rehypeHighlight]}
                components={{
                  a: ({ node, ...props }) => (
                    <a
                      {...props}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-blue-600 hover:text-blue-700 underline"
                    />
                  ),
                  code: ({ node, inline, ...props }) => (
                    <code
                      {...props}
                      className={cn(
                        inline
                          ? 'bg-gray-100 text-pink-600 px-1.5 py-0.5 rounded text-sm'
                          : 'block bg-gray-900 text-gray-100 p-3 rounded-lg overflow-x-auto'
                      )}
                    />
                  ),
                }}
              >
                {message.content}
              </ReactMarkdown>

              {/* Streaming Indicator */}
              {isStreaming && (
                <motion.span
                  animate={{ opacity: [1, 0.3, 1] }}
                  transition={{ duration: 1.5, repeat: Infinity }}
                  className="inline-block w-1 h-4 bg-blue-600 ml-1"
                />
              )}
            </div>
          )}
        </div>

        {/* Citations - CRITICAL FOR FIXING MISSING CITATIONS */}
        {!isUser && message.citations && message.citations.length > 0 && (
          <div className="pt-4 border-t border-gray-200">
            <h3 className="text-sm font-semibold text-gray-900 mb-3 flex items-center gap-2">
              <LinkIcon className="w-4 h-4" />
              Sources & Citations ({message.citations.length})
            </h3>
            <div className="space-y-2">
              {message.citations.map((citation, idx) => (
                <CitationBadge
                  key={citation.id}
                  citation={citation}
                  number={idx + 1}
                />
              ))}
            </div>
          </div>
        )}

        {/* Confidence Score */}
        {!isUser && message.confidence_score !== undefined && (
          <div className="flex items-center gap-2 text-xs text-gray-500">
            <span>Confidence:</span>
            <div className="flex-1 max-w-[200px] h-1.5 bg-gray-200 rounded-full overflow-hidden">
              <div
                className={cn(
                  'h-full rounded-full transition-all',
                  message.confidence_score >= 0.8
                    ? 'bg-green-500'
                    : message.confidence_score >= 0.6
                    ? 'bg-yellow-500'
                    : 'bg-red-500'
                )}
                style={{ width: `${message.confidence_score * 100}%` }}
              />
            </div>
            <span className="font-medium">
              {(message.confidence_score * 100).toFixed(0)}%
            </span>
          </div>
        )}

        {/* Related Topics */}
        {!isUser && message.related_topics && message.related_topics.length > 0 && (
          <RelatedTopicsBadge topics={message.related_topics} />
        )}

        {/* Timestamp */}
        <div className="text-xs text-gray-400">
          {message.timestamp.toLocaleTimeString([], {
            hour: '2-digit',
            minute: '2-digit',
          })}
        </div>
      </div>
    </motion.div>
  );
};
