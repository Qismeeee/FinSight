import { useState, forwardRef } from 'react';
import { motion } from 'framer-motion';
import { Copy, Check, Sparkles, User, AlertCircle, RefreshCw, Bot, Clock } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { FeedbackButtons } from './FeedbackButtons';
import { AgentActivityBadges } from './AgentActivityLog';
import { cn } from '@/lib/utils';
import { formatDateTime } from '@/utils/format';
import { ChatMessage } from '@/types';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

const isErrorMessage = (content: string): boolean => {
  const errorPatterns = [
    /HTTP \d{3}/i,
    /Không thể lấy/i,
    /Không thể phân tích/i,
    /Không thể xử lý/i,
    /Xin lỗi, tôi không thể/i,
    /"detail":\s*"Not Found"/i,
    /Error:/i,
  ];
  return errorPatterns.some(pattern => pattern.test(content));
};

const getFriendlyErrorMessage = (content: string): string => {
  if (/HTTP 404|Not Found/i.test(content)) {
    return "Xin lỗi, tôi không thể truy cập dữ liệu của bạn lúc này. Hãy thử lại sau hoặc kiểm tra kết nối.";
  }
  if (/HTTP 500|Internal Server/i.test(content)) {
    return "Có lỗi xảy ra từ hệ thống. Vui lòng thử lại sau ít phút.";
  }
  if (/Không thể/i.test(content)) {
    return content.split('\n')[0].replace(/HTTP \d{3}.*/, '').trim() || "Có lỗi xảy ra. Vui lòng thử lại.";
  }
  return "Đã xảy ra lỗi. Vui lòng thử lại sau.";
};

interface MessageBubbleProps {
  message: ChatMessage;
  isLatest?: boolean;
  onCopy?: (content: string) => void;
  onFeedback?: (messageId: string, rating: 'up' | 'down') => Promise<void>;
  userAvatarUrl?: string;
}

export const MessageBubble = forwardRef<HTMLDivElement, MessageBubbleProps>(
  function MessageBubble({ message, isLatest, onCopy, onFeedback, userAvatarUrl }, ref) {
  const [copied, setCopied] = useState(false);
  const isUser = message.role === 'user';
  const hasError = !isUser && isErrorMessage(message.content);
  const displayContent = hasError ? getFriendlyErrorMessage(message.content) : message.content;

  const handleCopy = async () => {
    if (onCopy) {
      onCopy(message.content);
    } else {
      await navigator.clipboard.writeText(message.content);
    }
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleFeedback = async (rating: 'up' | 'down') => {
    if (onFeedback && message.assistantMessageId) {
      await onFeedback(message.assistantMessageId, rating);
    }
  };

  const formatContent = (content: string) => {
    // Parse markdown tables first
    const tableRegex = /\|(.+)\|\n\|[-\s|:]+\|\n((?:\|.+\|\n?)+)/g;
    let processedContent = content.trim();
    
    processedContent = processedContent.replace(tableRegex, (match, header, rows) => {
      const headers = header.split('|').map((h: string) => h.trim()).filter((h: string) => h);
      const rowLines = rows.trim().split('\n');
      
      let tableHtml = `<div class="my-4 overflow-x-auto"><table class="min-w-full border-collapse border border-border rounded-lg overflow-hidden"><thead><tr class="bg-muted/50">`;
      
      headers.forEach((h: string) => {
        tableHtml += `<th class="px-4 py-2.5 text-left text-sm font-semibold text-foreground border-b border-border">${h}</th>`;
      });
      
      tableHtml += `</tr></thead><tbody>`;
      
      rowLines.forEach((row: string, idx: number) => {
        const cells = row.split('|').map((c: string) => c.trim()).filter((c: string) => c);
        if (cells.length === headers.length) {
          tableHtml += `<tr class="${idx % 2 === 0 ? 'bg-background' : 'bg-muted/20'} hover:bg-muted/40 transition-colors">`;
          cells.forEach((cell: string) => {
            tableHtml += `<td class="px-4 py-2.5 text-sm text-foreground border-b border-border/50">${cell}</td>`;
          });
          tableHtml += `</tr>`;
        }
      });
      
      tableHtml += `</tbody></table></div>`;
      return tableHtml;
    });
    
    // Auto-fix unmatched ** và * để tránh đoạn text bị in đậm/nghiêng toàn bộ
    const boldMarkers = (processedContent.match(/\*\*/g) || []).length;
    if (boldMarkers % 2 !== 0) {
      processedContent += "**";
    }
    const italicMarkers = (processedContent.match(/(^|[^*])\*([^*]|$)/g) || []).length;
    if (italicMarkers % 2 !== 0) {
      processedContent += "*";
    }

    // Đảm bảo mỗi heading/bullet bắt đầu trên dòng riêng
    processedContent = processedContent
      .replace(/^(###?\s+)/gm, '\n$1')
      .replace(/^\*\s+/gm, '- ')
      .replace(/^\d+\.\s+/gm, (m) => '\n' + m);
    
    // Then process other markdown (simple, không cố parse Markdown đầy đủ)
    return (
      '<div class="prose-content"><p class="my-2">' +
      processedContent
        .replace(/\n###\s*(.+)/g, '</p><h3 class="text-base font-semibold mt-4 mb-2 text-foreground">$1</h3><p class="my-2">')
        .replace(/\n##\s*(.+)/g, '</p><h2 class="text-lg font-semibold mt-5 mb-3 text-foreground">$1</h2><p class="my-2">')
        .replace(/\n#\s*(.+)/g, '</p><h1 class="text-xl font-bold mt-6 mb-3 text-foreground">$1</h1><p class="my-2">')
        .replace(/\*\*([^*]+)\*\*/g, '<strong class="font-semibold text-foreground">$1</strong>')
        .replace(/\*([^*]+)\*/g, '<em>$1</em>')
        .replace(/`([^`]+)`/g, '<code class="px-1.5 py-0.5 bg-muted text-xs rounded font-mono text-primary">$1</code>')
        .replace(/\n- /g, '<br/>• ')
        .replace(/\n\n/g, '</p><p class="my-2">')
        .replace(/\n/g, '<br/>') +
      '</p></div>'
    );
  };

  // Resolve citation URL to full URL
  const resolveCitationUrl = (url?: string): string | undefined => {
    if (!url) return undefined;
    if (url.startsWith('http://') || url.startsWith('https://')) return url;
    return `${API_BASE_URL}${url}`;
  };

  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, y: 16, scale: 0.97 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={{
        type: 'spring',
        stiffness: 280,
        damping: 28,
        delay: isLatest ? 0 : 0,
      }}
      className={cn(
        'flex gap-3 sm:gap-4 group',
        isUser ? 'justify-end' : 'justify-start'
      )}
    >
      {/* Avatar - Assistant only */}
      {!isUser && (
        <motion.div
          initial={{ scale: 0.5, opacity: 0 }}
          animate={{ scale: 1, opacity: 1 }}
          transition={{ type: 'spring', stiffness: 300, damping: 20, delay: 0.05 }}
          className={cn(
            'flex-shrink-0 w-10 h-10 rounded-full flex items-center justify-center',
            'chat-avatar',
            hasError
              ? 'bg-gradient-to-br from-amber-500 to-orange-600 shadow-lg shadow-amber-500/30'
              : 'chat-avatar-ai'
          )}
        >
          {hasError ? (
            <AlertCircle className="w-5 h-5 text-white" />
          ) : (
            <Bot className="w-5 h-5 text-white" />
          )}
        </motion.div>
      )}

      {/* Message Container */}
      <div
        className={cn(
          'flex flex-col gap-1.5 max-w-[85%] sm:max-w-[75%] lg:max-w-[70%]',
          isUser && 'items-end'
        )}
      >
        {/* Message Bubble */}
        <motion.div
          initial={{ scale: 0.95, opacity: 0 }}
          animate={{ scale: 1, opacity: 1 }}
          transition={{ type: 'spring', stiffness: 280, damping: 24, delay: 0.05 }}
          className={cn(
            'relative px-4 sm:px-5 py-3.5 sm:py-4',
            'chat-bubble-enhanced',
            isUser
              ? cn(
                  'chat-bubble-user-enhanced',
                  'rounded-2xl rounded-tr-md'
                )
              : hasError
              ? cn(
                  'rounded-2xl rounded-tl-md',
                  'bg-gradient-to-br from-amber-50 to-orange-50',
                  'dark:from-amber-950/40 dark:to-orange-950/40',
                  'border-2 border-amber-300/60 dark:border-amber-700/50',
                  'shadow-lg shadow-amber-500/10'
                )
              : cn(
                  'chat-bubble-assistant-enhanced',
                  'rounded-2xl rounded-tl-md'
                )
          )}
        >
          {/* Assistant Header */}
          {!isUser && (
            <div
              className={cn(
                'flex items-center justify-between gap-3 mb-3 pb-2.5',
                'border-b',
                hasError
                  ? 'border-amber-300/50 dark:border-amber-700/40'
                  : 'border-border/50'
              )}
            >
              <div className="flex items-center gap-2">
                {hasError ? (
                  <span className="text-xs font-semibold text-amber-700 dark:text-amber-300 flex items-center gap-1.5">
                    <AlertCircle className="w-3.5 h-3.5" />
                    Có lỗi xảy ra
                  </span>
                ) : (
                  <span className="text-xs font-semibold text-primary flex items-center gap-1.5">
                    <Sparkles className="w-3.5 h-3.5" />
                    Cố vấn tài chính AI
                  </span>
                )}
              </div>

              {/* Copy Button */}
              <Button
                size="icon"
                variant="ghost"
                onClick={handleCopy}
                className={cn(
                  'h-7 w-7 p-0 rounded-full',
                  'opacity-0 group-hover:opacity-100 transition-all duration-200',
                  'hover:bg-muted/80 dark:hover:bg-muted/60',
                  'hover:scale-110'
                )}
                title={copied ? 'Đã sao chép!' : 'Sao chép'}
              >
                {copied ? (
                  <Check className="w-3.5 h-3.5 text-emerald-500" />
                ) : (
                  <Copy className="w-3.5 h-3.5 text-muted-foreground" />
                )}
              </Button>
            </div>
          )}

          {/* Message Content */}
          <div
            className={cn(
              'text-sm leading-relaxed',
              isUser
                ? 'text-primary-foreground'
                : hasError
                ? 'text-amber-900 dark:text-amber-100'
                : 'text-foreground'
            )}
            dangerouslySetInnerHTML={{
              __html: !isUser ? formatContent(displayContent) : message.content,
            }}
          />

          {/* Citations - ChatGPT style */}
          {!isUser && !hasError && message.citations && message.citations.length > 0 && (
            <div className="mt-3 pt-2 border-t border-border/30">
              <div className="flex items-center gap-1.5 mb-2">
                <svg className="w-3.5 h-3.5 text-muted-foreground" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                </svg>
                <span className="text-[11px] font-semibold text-muted-foreground">
                  Nguồn tham khảo
                </span>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {message.citations.map((citation, idx) => {
                  const href = resolveCitationUrl(citation.url);
                  
                  return href ? (
                    <a
                      key={citation.doc_id || idx}
                      href={href}
                      target="_blank"
                      rel="noopener noreferrer"
                      className={cn(
                        "inline-flex items-center gap-1 px-2 py-1 rounded-md text-[11px]",
                        "bg-primary/10 hover:bg-primary/20 text-primary",
                        "transition-colors duration-150 cursor-pointer",
                        "border border-primary/20 hover:border-primary/40"
                      )}
                      title={citation.content || citation.title}
                    >
                      <span className="font-medium">[{idx + 1}]</span>
                      <span className="max-w-[150px] truncate">{citation.title}</span>
                      {citation.page && (
                        <span className="text-muted-foreground">tr.{citation.page}</span>
                      )}
                      <svg className="w-3 h-3 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10 6H6a2 2 0 00-2 2v10a2 2 0 002 2h10a2 2 0 002-2v-4M14 4h6m0 0v6m0-6L10 14" />
                      </svg>
                    </a>
                  ) : (
                    <span
                      key={citation.doc_id || idx}
                      className={cn(
                        "inline-flex items-center gap-1 px-2 py-1 rounded-md text-[11px]",
                        "bg-muted text-muted-foreground",
                        "border border-border"
                      )}
                      title={citation.content || citation.title}
                    >
                      <span className="font-medium">[{idx + 1}]</span>
                      <span className="max-w-[150px] truncate">{citation.title}</span>
                    </span>
                  );
                })}
              </div>
            </div>
          )}

          {/* Retry Suggestion for Errors */}
          {hasError && (
            <motion.div 
              initial={{ opacity: 0, y: 5 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.2 }}
              className="flex items-center gap-2 mt-3 pt-3 border-t border-amber-300/50 dark:border-amber-700/40"
            >
              <RefreshCw className="w-3.5 h-3.5 text-amber-600 dark:text-amber-400" />
              <span className="text-xs text-amber-700 dark:text-amber-300">
                Thử gửi lại câu hỏi hoặc đặt câu hỏi khác về tài chính
              </span>
            </motion.div>
          )}

          {/* Agent Activity Badges - Assistant only */}
          {!isUser && !hasError && message.agentActivities && message.agentActivities.length > 0 && (
            <div className="mt-3 pt-2 border-t border-border/30">
              <AgentActivityBadges activities={message.agentActivities} />
            </div>
          )}

          {/* Timestamp & Actions */}
          <div
            className={cn(
              'flex items-center justify-between mt-3 pt-2 gap-3',
              !hasError && !message.agentActivities?.length && 'border-t border-border/30'
            )}
          >
            <div className="flex items-center gap-2">
            <span
              className={cn(
                'text-[11px] font-medium',
                isUser
                  ? 'text-primary-foreground/70'
                  : hasError
                  ? 'text-amber-600/80 dark:text-amber-400/80'
                  : 'text-muted-foreground'
              )}
            >
              {formatDateTime(message.timestamp)}
            </span>
              {/* Processing time - Assistant only */}
              {!isUser && !hasError && message.processingTimeMs && (
                <span className="text-[10px] text-muted-foreground/70 flex items-center gap-0.5">
                  <Clock className="w-2.5 h-2.5" />
                  {message.processingTimeMs < 1000 
                    ? `${message.processingTimeMs}ms` 
                    : `${(message.processingTimeMs / 1000).toFixed(1)}s`
                  }
                </span>
              )}
            </div>

            {/* Feedback Buttons - Assistant only (hide for errors) */}
            {!isUser && !hasError && message.assistantMessageId && onFeedback && (
              <div className="opacity-0 group-hover:opacity-100 transition-opacity duration-200">
                <FeedbackButtons
                  messageId={message.assistantMessageId}
                  conversationId={message.conversationId}
                  initialRating={message.helpfulRating}
                  onRate={handleFeedback}
                  disabled={!message.conversationId}
                />
              </div>
            )}
          </div>
        </motion.div>

        {/* User Copy Button (outside bubble) */}
        {isUser && (
          <Button
            size="icon"
            variant="ghost"
            onClick={handleCopy}
            className={cn(
              'h-6 w-6 p-0 rounded-full',
              'opacity-0 group-hover:opacity-100 transition-all duration-200',
              'hover:bg-muted/80 dark:hover:bg-muted/60',
              'hover:scale-110'
            )}
            title={copied ? 'Đã sao chép!' : 'Sao chép'}
          >
            {copied ? (
              <Check className="w-3 h-3 text-emerald-500" />
            ) : (
              <Copy className="w-3 h-3 text-muted-foreground" />
            )}
          </Button>
        )}
      </div>

      {/* Avatar - User only */}
      {isUser && (
        <motion.div
          initial={{ scale: 0.5, opacity: 0 }}
          animate={{ scale: 1, opacity: 1 }}
          transition={{ type: 'spring', stiffness: 300, damping: 20, delay: 0.05 }}
          className="flex-shrink-0 w-9 h-9 rounded-full overflow-hidden chat-avatar chat-avatar-user flex items-center justify-center"
        >
          {(message.avatarUrl || userAvatarUrl) ? (
            <img
              src={`${API_BASE_URL}${message.avatarUrl || userAvatarUrl}`}
              alt="User avatar"
              className="w-full h-full object-cover"
              referrerPolicy="no-referrer"
              onError={(e) => {
                e.currentTarget.style.display = 'none';
                e.currentTarget.nextElementSibling?.classList.remove('hidden');
              }}
            />
          ) : null}
          <User className={cn("w-4 h-4 text-white", (message.avatarUrl || userAvatarUrl) && "hidden")} />
        </motion.div>
      )}
    </motion.div>
  );
});

// Typing Indicator Component with Agent Activity
interface TypingIndicatorProps {
  currentAgent?: string;
  agentDescription?: string;
}

export function TypingIndicator({ currentAgent, agentDescription }: TypingIndicatorProps = {}) {
  // Agent-specific styling
  const agentStyles: Record<string, { color: string; label: string }> = {
    budget: { color: 'text-emerald-500', label: 'Budget Agent' },
    education: { color: 'text-blue-500', label: 'Education Agent' },
    report: { color: 'text-purple-500', label: 'Report Agent' },
    market_data: { color: 'text-orange-500', label: 'Market Agent' },
    guardian: { color: 'text-red-500', label: 'Guardian Agent' },
    orchestrator: { color: 'text-indigo-500', label: 'Orchestrator' },
  };

  const style = currentAgent ? agentStyles[currentAgent] : null;
  const displayText = agentDescription || (style?.label ? `${style.label} đang xử lý...` : 'Đang suy nghĩ...');

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -20 }}
      className="flex gap-3 sm:gap-4"
    >
      {/* Avatar */}
      <div className="flex-shrink-0 w-10 h-10 rounded-full chat-avatar chat-avatar-ai flex items-center justify-center">
        <Bot className="w-5 h-5 text-white" />
      </div>

      {/* Typing Animation */}
      <div className="px-5 py-4 rounded-2xl rounded-tl-md chat-bubble-assistant-enhanced">
        <div className="flex items-center gap-2">
          <div className="chat-typing-indicator">
            <span className={cn("chat-typing-dot", style?.color || "bg-primary")} />
            <span className={cn("chat-typing-dot", style?.color || "bg-primary")} />
            <span className={cn("chat-typing-dot", style?.color || "bg-primary")} />
          </div>
          <span className={cn(
            "text-xs font-medium ml-1",
            style?.color || "text-muted-foreground"
          )}>
            {displayText}
          </span>
        </div>
      </div>
    </motion.div>
  );
}
