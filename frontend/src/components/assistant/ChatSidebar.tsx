import { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { ScrollArea } from '@/components/ui/scroll-area';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';
import { ConversationSummary } from '@/types';
import { Plus, MoreHorizontal, Pencil, Trash2, MessageSquare, Check, X, Search, Clock, Bot, Sparkles } from 'lucide-react';
import { cn } from '@/lib/utils';
import { formatDistanceToNow } from 'date-fns';
import { vi, enUS } from 'date-fns/locale';
import { useTranslation } from '@/i18n';

interface ChatSidebarProps {
  readonly conversations: ConversationSummary[];
  readonly selectedId: string | null;
  readonly isLoading?: boolean;
  readonly onSelect: (id: string) => void;
  readonly onNewChat: () => void;
  readonly onRename: (id: string, newTitle: string) => Promise<boolean>;
  readonly onDelete: (id: string) => Promise<boolean>;
  readonly onSearch?: (query: string) => void;
}

export function ChatSidebar({
  conversations,
  selectedId,
  isLoading,
  onSelect,
  onNewChat,
  onRename,
  onDelete,
  onSearch,
}: ChatSidebarProps) {
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editTitle, setEditTitle] = useState('');
  const [searchQuery, setSearchQuery] = useState('');
  const { language, t } = useTranslation();

  const handleStartEdit = (conversation: ConversationSummary) => {
    setEditingId(conversation.conversation_id);
    setEditTitle(conversation.title);
  };

  const handleSaveEdit = async (id: string) => {
    if (editTitle.trim()) {
      const success = await onRename(id, editTitle.trim());
      if (!success) {
        console.error('Failed to rename conversation');
      }
    }
    setEditingId(null);
    setEditTitle('');
  };

  const handleCancelEdit = () => {
    setEditingId(null);
    setEditTitle('');
  };

  const handleDelete = async (id: string) => {
    const success = await onDelete(id);
    if (!success) {
      console.error('Failed to delete conversation');
    }
  };

  const formatTime = (dateStr: string | null) => {
    if (!dateStr) return '';
    try {
      return formatDistanceToNow(new Date(dateStr), {
        addSuffix: true,
        locale: language === 'en' ? enUS : vi,
      });
    } catch {
      return '';
    }
  };

  const handleSearchChange = (value: string) => {
    setSearchQuery(value);
    if (onSearch) {
      onSearch(value);
    }
  };

  const filteredConversations = conversations;

  const groupConversations = () => {
    const now = new Date();
    const today: ConversationSummary[] = [];
    const yesterday: ConversationSummary[] = [];
    const thisWeek: ConversationSummary[] = [];
    const older: ConversationSummary[] = [];

    filteredConversations.forEach((conv) => {
      if (!conv.last_message_at) {
        older.push(conv);
        return;
      }

      const date = new Date(conv.last_message_at);
      const diffDays = Math.floor((now.getTime() - date.getTime()) / (1000 * 60 * 60 * 24));

      if (diffDays === 0) {
        today.push(conv);
      } else if (diffDays === 1) {
        yesterday.push(conv);
      } else if (diffDays <= 7) {
        thisWeek.push(conv);
      } else {
        older.push(conv);
      }
    });

    return [
      { title: t('ai.sidebar.today'), conversations: today },
      { title: t('ai.sidebar.yesterday'), conversations: yesterday },
      { title: t('ai.sidebar.thisWeek'), conversations: thisWeek },
      { title: t('ai.sidebar.older'), conversations: older },
    ].filter((group) => group.conversations.length > 0);
  };

  const groups = groupConversations();

  return (
    <div className="flex flex-col h-full chat-glass-panel rounded-2xl overflow-hidden">
      {/* Header */}
      <div className="p-4 border-b border-border/50">
        {/* Logo & Title */}
        <div className="flex items-center gap-3 mb-4">
          <div className="w-11 h-11 rounded-xl bg-gradient-to-br from-primary to-primary/80 flex items-center justify-center shadow-lg shadow-primary/30">
            <Bot className="w-6 h-6 text-white" />
          </div>
          <div className="flex-1">
            <h2 className="text-sm font-bold text-foreground">
              Trợ lý tài chính AI
            </h2>
            <p className="text-xs text-muted-foreground">
              Lịch sử tư vấn & phân tích
            </p>
          </div>
        </div>

        {/* New Chat Button */}
        <motion.div whileHover={{ scale: 1.01 }} whileTap={{ scale: 0.99 }}>
          <Button
            onClick={onNewChat}
            className={cn(
              'w-full justify-start gap-2.5 h-11 rounded-xl',
              'bg-gradient-to-r from-primary to-primary/85',
              'hover:from-primary/90 hover:to-primary',
              'text-primary-foreground',
              'shadow-lg shadow-primary/25 hover:shadow-xl hover:shadow-primary/30',
              'transition-all duration-200'
            )}
          >
            <Plus className="w-4 h-4" />
            <span className="font-semibold text-sm">Cuộc trò chuyện mới</span>
          </Button>
        </motion.div>

        {/* Search */}
        <div className="relative mt-3">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground/60" />
          <Input
            value={searchQuery}
            onChange={(e) => handleSearchChange(e.target.value)}
            placeholder="Tìm kiếm..."
            className={cn(
              'pl-9 h-10 rounded-xl',
              'bg-muted/50 dark:bg-muted/30',
              'border-border/50',
              'focus:border-primary/50 focus:ring-2 focus:ring-primary/10',
              'placeholder:text-muted-foreground/60',
              'text-sm'
            )}
          />
        </div>
      </div>

      {/* Conversations List */}
      <ScrollArea className="flex-1 chat-scrollbar">
        <div className="p-2">
          {isLoading ? (
            <div className="flex flex-col items-center justify-center py-12">
              <div className="chat-typing-indicator mb-3">
                <span className="chat-typing-dot bg-primary" />
                <span className="chat-typing-dot bg-primary" />
                <span className="chat-typing-dot bg-primary" />
              </div>
              <p className="text-sm text-muted-foreground">Đang tải...</p>
            </div>
          ) : filteredConversations.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-12 px-4 text-center">
              <div className="w-14 h-14 rounded-xl bg-muted/50 flex items-center justify-center mb-4">
                <MessageSquare className="w-7 h-7 text-muted-foreground/50" />
              </div>
              <p className="text-sm font-semibold text-foreground mb-1">
                {searchQuery ? 'Không tìm thấy' : 'Chưa có cuộc trò chuyện'}
              </p>
              <p className="text-xs text-muted-foreground">
                {searchQuery
                  ? 'Thử tìm kiếm với từ khóa khác'
                  : 'Bắt đầu tư vấn tài chính với AI'}
              </p>
            </div>
          ) : (
            <div className="space-y-5">
              {groups.map((group, groupIndex) => (
                <motion.div
                  key={group.title}
                  initial={{ opacity: 0, y: 15 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: groupIndex * 0.08 }}
                >
                  {/* Group Header */}
                  <div className="flex items-center gap-2 px-3 py-2 mb-1.5">
                    <Clock className="w-3 h-3 text-muted-foreground/60" />
                    <h3 className="text-[11px] font-bold text-muted-foreground uppercase tracking-wider">
                      {group.title}
                    </h3>
                  </div>

                  {/* Conversations in Group */}
                  <div className="space-y-1">
                    <AnimatePresence mode="popLayout">
                      {group.conversations.map((conversation, index) => (
                        <motion.div
                          key={conversation.conversation_id}
                          initial={{ opacity: 0, x: -15 }}
                          animate={{ opacity: 1, x: 0 }}
                          exit={{ opacity: 0, x: 15 }}
                          transition={{ delay: index * 0.03 }}
                          layout
                          className={cn(
                            'group relative rounded-xl transition-all duration-200',
                            'chat-sidebar-item',
                            selectedId === conversation.conversation_id && 'chat-sidebar-item-active'
                          )}
                        >
                          {editingId === conversation.conversation_id ? (
                            <div className="flex items-center gap-1 p-2">
                              <Input
                                value={editTitle}
                                onChange={(e) => setEditTitle(e.target.value)}
                                onKeyDown={(e) => {
                                  if (e.key === 'Enter') {
                                    handleSaveEdit(conversation.conversation_id);
                                  } else if (e.key === 'Escape') {
                                    handleCancelEdit();
                                  }
                                }}
                                className="h-8 text-sm rounded-lg"
                                autoFocus
                              />
                              <Button
                                size="icon"
                                variant="ghost"
                                className="h-8 w-8 rounded-lg hover:bg-emerald-500/10"
                                onClick={() => handleSaveEdit(conversation.conversation_id)}
                              >
                                <Check className="h-4 w-4 text-emerald-500" />
                              </Button>
                              <Button
                                size="icon"
                                variant="ghost"
                                className="h-8 w-8 rounded-lg hover:bg-destructive/10"
                                onClick={handleCancelEdit}
                              >
                                <X className="h-4 w-4 text-destructive" />
                              </Button>
                            </div>
                          ) : (
                            <button
                              onClick={() => onSelect(conversation.conversation_id)}
                              className="w-full text-left p-3 pr-10 rounded-xl"
                            >
                              <div className="flex items-start gap-3">
                                <div
                                  className={cn(
                                    'w-9 h-9 rounded-lg flex items-center justify-center flex-shrink-0',
                                    'transition-all duration-200',
                                    selectedId === conversation.conversation_id
                                      ? 'bg-primary/15 shadow-sm'
                                      : 'bg-muted/60'
                                  )}
                                >
                                  <MessageSquare
                                    className={cn(
                                      'w-4 h-4 transition-colors duration-200',
                                      selectedId === conversation.conversation_id
                                        ? 'text-primary'
                                        : 'text-muted-foreground/70'
                                    )}
                                  />
                                </div>

                                <div className="flex-1 min-w-0">
                                  <p
                                    className={cn(
                                      'text-sm font-semibold transition-colors duration-200 line-clamp-2',
                                      selectedId === conversation.conversation_id
                                        ? 'text-primary'
                                        : 'text-foreground'
                                    )}
                                    title={conversation.title}
                                  >
                                    {conversation.title}
                                  </p>
                                  <p className="text-[11px] text-muted-foreground/70 mt-1 font-medium">
                                    {formatTime(conversation.last_message_at)}
                                  </p>
                                </div>
                              </div>
                            </button>
                          )}

                          {editingId !== conversation.conversation_id && (
                            <DropdownMenu>
                              <DropdownMenuTrigger asChild>
                                <Button
                                  size="icon"
                                  variant="ghost"
                                  className={cn(
                                    'absolute right-2 top-1/2 -translate-y-1/2 h-7 w-7 rounded-lg',
                                    'opacity-0 group-hover:opacity-100',
                                    'transition-all duration-200',
                                    'hover:bg-muted/80 dark:hover:bg-muted/60'
                                  )}
                                >
                                  <MoreHorizontal className="h-4 w-4 text-muted-foreground" />
                                </Button>
                              </DropdownMenuTrigger>
                              <DropdownMenuContent align="end" className="w-40 rounded-xl">
                                <DropdownMenuItem
                                  onClick={() => handleStartEdit(conversation)}
                                  className="gap-2 rounded-lg"
                                >
                                  <Pencil className="w-4 h-4" />
                                  Đổi tên
                                </DropdownMenuItem>
                                <DropdownMenuItem
                                  onClick={() => handleDelete(conversation.conversation_id)}
                                  className="gap-2 text-destructive focus:text-destructive rounded-lg"
                                >
                                  <Trash2 className="w-4 h-4" />
                                  Xóa
                                </DropdownMenuItem>
                              </DropdownMenuContent>
                            </DropdownMenu>
                          )}
                        </motion.div>
                      ))}
                    </AnimatePresence>
                  </div>
                </motion.div>
              ))}
            </div>
          )}
        </div>
      </ScrollArea>

      {/* Footer */}
      <div className="p-3 border-t border-border/50">
        <div className="flex items-center justify-between text-[11px] text-muted-foreground">
          <span className="font-medium">{conversations.length} cuộc trò chuyện</span>
          <span className="flex items-center gap-1.5">
            <Sparkles className="w-3 h-3 text-primary" />
            <span className="font-semibold">FinSight AI</span>
          </span>
        </div>
      </div>
    </div>
  );
}
