import { useState, useEffect, useRef } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { PageContainer } from "@/components/layout/PageContainer";
import { ScrollArea } from "@/components/ui/scroll-area";
import { ChatSidebar } from "@/components/assistant/ChatSidebar";
import { ModelSelector, AIModel } from "@/components/assistant/ModelSelector";
import { MessageBubble, TypingIndicator } from "@/components/assistant/MessageBubble";
import { ChatMessage } from "@/types";
import { MessageInput } from "@/components/assistant/MessageInput";
import { useConversations } from "@/hooks/useConversations";
import { useChat } from "@/hooks/useChat";
import { useAuthStore } from "@/store/useAuthStore";
import { useTranslation } from "@/i18n";
import { AI_QUICK_ACTIONS } from "@/utils/constants";
import { PanelLeftClose, PanelLeft, Sparkles, TrendingUp, Wallet, PiggyBank, Bot, MessageCircle, Download } from "lucide-react";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { exportConversationPDF } from "@/services/conversationService";
import { toast } from "sonner";

const getAIModels = (t: (key: string) => string): AIModel[] => [
  {
    id: "deepseek-chat",
    label: "Deepseek Chat",
    description: t('assistant.models.deepseekChat'),
    badge: "Default"
  },
  {
    id: "gpt-4o-mini",
    label: "OpenAI GPT-4o Mini",
    description: t('assistant.models.gpt4oMini')
  },
  {
    id: "gemini-2.0-flash",
    label: "Google Gemini 2.0 Flash",
    description: t('assistant.models.geminiFlash'),
    badge: "Fast"
  },
  {
    id: "qwen3-vietnamese",
    label: "Vietnamese LLM (Qwen3)",
    description: t('assistant.models.qwenVietnamese'),
    badge: "🇻🇳"
  },
];

const QUICK_ACTION_ICONS = [TrendingUp, Wallet, PiggyBank, Sparkles];

export default function Assistant() {
  const [input, setInput] = useState("");
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const conversations = useConversations();
  const chat = useChat();
  const { user } = useAuthStore();
  const { t } = useTranslation();

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [chat.messages]);

  const handleSelectConversation = async (id: string) => {
    const messages = await conversations.select(id);
    if (messages.length > 0) {
      chat.setMessages(messages);
      chat.setConversationId(id);
    }
  };

  const handleNewChat = () => {
    conversations.createNew();
    chat.clearMessages();
  };

  const handleSend = async (message: string, options?: { files?: File[] }) => {
    if (!message.trim() && (!options?.files || options.files.length === 0)) return;
    
    if (options?.files && options.files.length > 0) {
      await chat.sendChatWithAttachments(message, options.files);
    } else {
      await chat.sendChatMessage(message);
    }

    if (chat.conversationId && !conversations.selectedId) {
      conversations.setSelectedId(chat.conversationId);
      await conversations.refresh();
    }
  };

  const handleFeedback = async (messageId: string, rating: 'up' | 'down') => {
    await chat.sendFeedback(messageId, rating);
  };

  const handleQuickAction = (action: string) => {
    // Gửi câu hỏi đã được dịch sang backend thay vì key i18n thô
    // để intent classifier/RAG xử lý đúng ngữ nghĩa.
    const localized = t(action);
    handleSend(localized);
  };

  const handleExportPDF = async () => {
    if (!chat.conversationId) {
      toast.error("No conversation selected");
      return;
    }
    try {
      const blob = await exportConversationPDF(chat.conversationId);
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `conversation-${chat.conversationId}.pdf`;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);
      toast.success("Conversation exported successfully");
    } catch (error) {
      toast.error("Failed to export conversation");
      console.error(error);
    }
  };

  const formattedMessages: ChatMessage[] = chat.messages.map((msg) => ({
    id: msg.id,
    role: msg.role,
    content: msg.content,
    timestamp: msg.timestamp,
    conversationId: msg.conversationId,
    assistantMessageId: msg.assistantMessageId,
    helpfulRating: msg.helpfulRating,
  }));

  return (
    <PageContainer
      title={t("assistant.title")}
      description={t("assistant.subtitle")}
    >
      <div className="flex h-[calc(100vh-12rem)] -mx-4 sm:-mx-6 gap-0">
        {/* Sidebar */}
        <AnimatePresence mode="wait">
          {sidebarOpen && (
            <motion.div
              initial={{ x: -300, opacity: 0 }}
              animate={{ x: 0, opacity: 1 }}
              exit={{ x: -300, opacity: 0 }}
              transition={{ type: "spring", damping: 25, stiffness: 200 }}
              className="w-[340px] flex-shrink-0 hidden lg:block"
            >
              <ChatSidebar
                conversations={conversations.conversations}
                selectedId={conversations.selectedId}
                isLoading={conversations.isLoading}
                onSelect={handleSelectConversation}
                onNewChat={handleNewChat}
                onRename={conversations.rename}
                onDelete={conversations.remove}
                onSearch={(query) => conversations.refresh(query || undefined)}
              />
            </motion.div>
          )}
        </AnimatePresence>

        {/* Main Chat Area */}
        <div className="flex-1 flex flex-col min-w-0">
          {/* Header */}
          <motion.div
            initial={{ y: -20, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            className={cn(
              'flex items-center gap-3 px-4 sm:px-6 py-3 mb-4',
              'bg-background/90 dark:bg-background/70',
              'border-b border-border/60',
              'backdrop-blur-xl',
              'sticky top-0 z-10'
            )}
          >
            {/* Toggle Sidebar Button */}
            <Button
              variant="ghost"
              size="icon"
              onClick={() => setSidebarOpen(!sidebarOpen)}
              className={cn(
                "hidden lg:flex h-9 w-9 rounded-lg",
                "hover:bg-muted/80 dark:hover:bg-muted/60",
                "transition-all duration-200"
              )}
              title={sidebarOpen ? "Ẩn lịch sử" : "Hiện lịch sử"}
            >
              {sidebarOpen ? (
                <PanelLeftClose className="w-5 h-5 text-muted-foreground" />
              ) : (
                <PanelLeft className="w-5 h-5 text-muted-foreground" />
              )}
            </Button>

            {/* Model Selector */}
            <ModelSelector
              models={getAIModels(t)}
              selectedModelId={chat.selectedModel}
              onSelectModel={chat.setSelectedModel}
              className="flex-1 max-w-xs"
            />

            {/* Export PDF Button */}
            {chat.conversationId && (
              <Button
                variant="outline"
                size="sm"
                onClick={handleExportPDF}
                className="gap-2"
              >
                <Download className="w-4 h-4" />
                <span className="hidden sm:inline">Export PDF</span>
              </Button>
            )}
          </motion.div>

          {/* Quick Actions */}
          <motion.div
            initial={{ y: 20, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            transition={{ delay: 0.1 }}
            className="px-4 sm:px-6 mb-4"
          >
            <div className="flex items-center gap-2 mb-3">
              <div className="w-6 h-6 rounded-lg bg-primary/10 flex items-center justify-center">
                <Sparkles className="w-3.5 h-3.5 text-primary" />
              </div>
              <p className="text-sm font-semibold text-foreground">
                {t("assistant.suggestionsTitle")}
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              {AI_QUICK_ACTIONS.slice(0, 4).map((action, i) => {
                const Icon = QUICK_ACTION_ICONS[i % QUICK_ACTION_ICONS.length];
                return (
                  <motion.button
                    key={i}
                    initial={{ scale: 0.8, opacity: 0 }}
                    animate={{ scale: 1, opacity: 1 }}
                    transition={{ delay: 0.15 + i * 0.05, type: "spring", stiffness: 300, damping: 20 }}
                    onClick={() => handleQuickAction(action)}
                    className="chat-quick-chip"
                  >
                    <span className="inline-flex h-5 w-5 items-center justify-center rounded-full bg-primary/10">
                      <Icon className="w-3 h-3 text-primary" />
                    </span>
                    <span className="truncate">{t(action)}</span>
                  </motion.button>
                );
              })}
            </div>
          </motion.div>

          {/* Messages Area */}
          <div className="flex-1 mx-4 sm:mx-6 mb-4 overflow-hidden rounded-3xl chat-glass-panel">
            <ScrollArea className="h-full p-4 sm:p-6 chat-scrollbar">
              <div className="space-y-6 max-w-4xl mx-auto">
                {formattedMessages.length === 0 ? (
                  <motion.div
                    initial={{ opacity: 0, y: 20 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="flex flex-col items-center justify-center py-12 sm:py-16 text-center px-6"
                  >
                    {/* Hero Icon */}
                    <motion.div 
                      initial={{ scale: 0 }}
                      animate={{ scale: 1 }}
                      transition={{ type: "spring", stiffness: 300, damping: 20, delay: 0.1 }}
                      className="relative mb-8"
                    >
                      <div className="w-24 h-24 rounded-3xl bg-gradient-to-br from-primary via-primary/90 to-primary/70 flex items-center justify-center shadow-2xl shadow-primary/40">
                        <Bot className="w-12 h-12 text-white" />
                      </div>
                      <motion.div
                        initial={{ scale: 0 }}
                        animate={{ scale: 1 }}
                        transition={{ delay: 0.3, type: "spring" }}
                        className="absolute -bottom-2 -right-2 w-8 h-8 rounded-full bg-gradient-to-br from-emerald-400 to-emerald-600 flex items-center justify-center shadow-lg border-3 border-background"
                      >
                        <MessageCircle className="w-4 h-4 text-white" />
                      </motion.div>
                    </motion.div>

                    {/* Welcome Badge */}
                    <motion.div
                      initial={{ opacity: 0, scale: 0.9 }}
                      animate={{ opacity: 1, scale: 1 }}
                      transition={{ delay: 0.15 }}
                      className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full bg-primary/10 text-primary text-sm font-medium mb-4"
                    >
                      <Sparkles className="w-4 h-4" />
                      {t("assistant.welcome.badge")}
                    </motion.div>

                    {/* Title */}
                    <motion.h3 
                      initial={{ opacity: 0, y: 10 }}
                      animate={{ opacity: 1, y: 0 }}
                      transition={{ delay: 0.2 }}
                      className="text-2xl sm:text-3xl font-bold text-foreground mb-4"
                    >
                      {t("assistant.welcome.title")}
                    </motion.h3>
                    
                    <motion.p 
                      initial={{ opacity: 0, y: 10 }}
                      animate={{ opacity: 1, y: 0 }}
                      transition={{ delay: 0.25 }}
                      className="text-muted-foreground mb-8 max-w-lg leading-relaxed text-base"
                    >
                      {t("assistant.welcome.description")}
                    </motion.p>

                    {/* Quick Actions in Empty State */}
                    <motion.div 
                      initial={{ opacity: 0, y: 10 }}
                      animate={{ opacity: 1, y: 0 }}
                      transition={{ delay: 0.3 }}
                      className="flex flex-wrap gap-3 justify-center max-w-xl"
                    >
                      {AI_QUICK_ACTIONS.slice(0, 4).map((action, i) => {
                        const Icon = QUICK_ACTION_ICONS[i % QUICK_ACTION_ICONS.length];
                        return (
                          <motion.button
                            key={i}
                            initial={{ scale: 0.8, opacity: 0 }}
                            animate={{ scale: 1, opacity: 1 }}
                            transition={{ delay: 0.35 + i * 0.05, type: "spring" }}
                            onClick={() => handleQuickAction(action)}
                            className="chat-quick-chip"
                          >
                            <span className="inline-flex h-5 w-5 items-center justify-center rounded-full bg-primary/10">
                              <Icon className="w-3 h-3 text-primary" />
                            </span>
                            <span>{t(action)}</span>
                          </motion.button>
                        );
                      })}
                    </motion.div>
                  </motion.div>
                ) : (
                  <>
                    <AnimatePresence mode="popLayout">
                      {formattedMessages.map((message, index) => (
                        <MessageBubble
                          key={message.id}
                          message={message}
                          isLatest={index === formattedMessages.length - 1}
                          onFeedback={handleFeedback}
                          userAvatarUrl={user?.avatar}
                        />
                      ))}
                    </AnimatePresence>

                    {/* Typing Indicator */}
                    {chat.isLoading && <TypingIndicator />}

                    {/* Auto-scroll anchor */}
                    <div ref={messagesEndRef} />
                  </>
                )}
              </div>
            </ScrollArea>
          </div>

          {/* Input Area */}
          <motion.div
            initial={{ y: 20, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            transition={{ delay: 0.2 }}
            className="px-4 sm:px-6 pb-4"
          >
            <div className="max-w-4xl mx-auto">
              <MessageInput
                value={input}
                onChange={setInput}
                onSend={handleSend}
                isLoading={chat.isLoading}
                placeholder={t("assistant.placeholder")}
              />
            </div>
          </motion.div>
        </div>
      </div>
    </PageContainer>
  );
}
