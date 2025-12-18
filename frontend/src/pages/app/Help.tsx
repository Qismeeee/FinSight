import { useState } from "react";
import { PageContainer } from "@/components/layout/PageContainer";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion";
import { useTranslation } from "@/i18n";
import { Link } from "react-router-dom";
import {
  Search,
  Rocket,
  Bot,
  Users,
  Shield,
  Mail,
  Phone,
  ArrowRight,
  HelpCircle,
  BookOpen,
  MessageCircle,
  ExternalLink,
  Clock,
} from "lucide-react";
import { cn } from "@/lib/utils";

interface FAQItem {
  question: string;
  answer: string;
}

interface FAQCategory {
  id: string;
  title: string;
  icon: React.ReactNode;
  iconBg: string;
  items: FAQItem[];
}

export default function Help() {
  const { t, language } = useTranslation();
  const [searchQuery, setSearchQuery] = useState("");

  const faqCategories: FAQCategory[] = [
    {
      id: "getting-started",
      title: language === "vi" ? "Bắt đầu" : "Getting Started",
      icon: <Rocket className="w-5 h-5" />,
      iconBg: "bg-blue-500",
      items: [
        {
          question:
            language === "vi"
              ? "Làm sao để thêm giao dịch?"
              : "How do I add a transaction?",
          answer:
            language === "vi"
              ? 'Vào trang Giao dịch và nhấn nút "Thêm giao dịch". Điền đầy đủ thông tin như loại giao dịch, số tiền, danh mục và mô tả, sau đó nhấn "Lưu".'
              : 'Go to the Transactions page and click "Add Transaction". Fill in the details like amount, category, and description, then click "Save".',
        },
        {
          question:
            language === "vi"
              ? "Làm sao để lập ngân sách tháng?"
              : "How do I set up a monthly budget?",
          answer:
            language === "vi"
              ? 'Truy cập trang Ngân sách, nhấn "Chỉnh sửa" và thiết lập số tiền cho từng danh mục chi tiêu. Hệ thống sẽ tự động theo dõi tiến độ sử dụng.'
              : 'Navigate to the Budget page, click "Edit" and set amounts for each spending category. The system will automatically track your progress.',
        },
      ],
    },
    {
      id: "ai-assistant",
      title: language === "vi" ? "Trợ lý AI" : "AI Assistant",
      icon: <Bot className="w-5 h-5" />,
      iconBg: "bg-purple-500",
      items: [
        {
          question:
            language === "vi"
              ? "Trợ lý AI có thể giúp gì?"
              : "What can the AI assistant help with?",
          answer:
            language === "vi"
              ? "Trợ lý AI có thể tư vấn về lập ngân sách, kế hoạch tiết kiệm, chuẩn bị Tết, quản lý nợ và nhiều vấn đề tài chính khác. Chỉ cần hỏi bằng tiếng Việt!"
              : "The AI assistant can provide budgeting advice, savings plans, Tet preparation tips, debt management strategies, and answers to various personal finance questions.",
        },
        {
          question:
            language === "vi"
              ? "Làm sao để nhận tư vấn cá nhân hóa?"
              : "How do I get personalized advice?",
          answer:
            language === "vi"
              ? "Chỉ cần đặt câu hỏi trong chat Trợ lý AI. Bạn ghi nhận càng nhiều giao dịch, AI càng hiểu rõ thói quen chi tiêu và đưa ra gợi ý phù hợp hơn."
              : "Simply ask questions in the AI Assistant chat. The more transactions you record, the better the AI can understand your spending patterns and provide tailored recommendations.",
        },
      ],
    },
    {
      id: "family",
      title: language === "vi" ? "Tính năng Gia đình" : "Family Features",
      icon: <Users className="w-5 h-5" />,
      iconBg: "bg-green-500",
      items: [
        {
          question:
            language === "vi"
              ? "Làm sao thêm thành viên gia đình?"
              : "How do I add family members?",
          answer:
            language === "vi"
              ? 'Vào trang Gia đình, nhấn "Mời thành viên", nhập email hoặc số điện thoại và chọn quyền phù hợp (chỉ xem, xem & chỉnh sửa, hoặc quản trị).'
              : 'Go to the Family page, click "Invite Member", enter their email or phone number, and select appropriate permissions (view only, view & edit, or admin).',
        },
        {
          question:
            language === "vi"
              ? "Thành viên gia đình có thể xem tất cả giao dịch của tôi không?"
              : "Can family members see all my transactions?",
          answer:
            language === "vi"
              ? "Bạn kiểm soát những gì thành viên gia đình có thể xem. Thiết lập quyền khi mời họ để cho phép chỉ xem ngân sách chung hoặc truy cập đầy đủ."
              : "You control what family members can see. Set permissions when inviting them to allow viewing only shared budgets or full access.",
        },
      ],
    },
    {
      id: "security",
      title: language === "vi" ? "Bảo mật & Quyền riêng tư" : "Security & Privacy",
      icon: <Shield className="w-5 h-5" />,
      iconBg: "bg-amber-500",
      items: [
        {
          question:
            language === "vi"
              ? "Dữ liệu của tôi có an toàn không?"
              : "Is my data secure?",
          answer:
            language === "vi"
              ? "Tất cả dữ liệu được mã hóa theo tiêu chuẩn bảo mật cao nhất. Chúng tôi không bao giờ chia sẻ thông tin của bạn với bên thứ ba mà không có sự đồng ý."
              : "All data is encrypted using industry-standard security. We never share your information with third parties without your consent.",
        },
        {
          question:
            language === "vi"
              ? "Làm sao để bật xác thực hai yếu tố?"
              : "How do I enable two-factor authentication?",
          answer:
            language === "vi"
              ? 'Vào Cài đặt > Bảo mật và bật "Xác thực hai yếu tố". Bạn sẽ nhận mã OTP qua điện thoại hoặc email đã đăng ký.'
              : 'Go to Settings > Security and enable "Two-Factor Authentication". You will receive OTP codes via your registered phone or email.',
        },
      ],
    },
  ];

  const filteredCategories = searchQuery
    ? faqCategories
        .map((category) => ({
          ...category,
          items: category.items.filter(
            (item) =>
              item.question.toLowerCase().includes(searchQuery.toLowerCase()) ||
              item.answer.toLowerCase().includes(searchQuery.toLowerCase())
          ),
        }))
        .filter((category) => category.items.length > 0)
    : faqCategories;

  const quickLinks = [
    {
      title:
        language === "vi" ? "Thêm giao dịch đầu tiên" : "Add your first transaction",
      description:
        language === "vi"
          ? "Bắt đầu theo dõi chi tiêu của bạn"
          : "Start tracking your expenses",
      href: "/app/transactions",
      icon: <BookOpen className="w-5 h-5" />,
      color: "text-blue-500",
      bg: "bg-blue-50 dark:bg-blue-950/30",
    },
    {
      title:
        language === "vi" ? "Thiết lập ngân sách tháng" : "Set up a monthly budget",
      description:
        language === "vi"
          ? "Kiểm soát chi tiêu hiệu quả"
          : "Control your spending effectively",
      href: "/app/budget",
      icon: <HelpCircle className="w-5 h-5" />,
      color: "text-green-500",
      bg: "bg-green-50 dark:bg-green-950/30",
    },
    {
      title:
        language === "vi" ? "Nói chuyện với Trợ lý AI" : "Talk to the AI assistant",
      description:
        language === "vi"
          ? "Nhận tư vấn tài chính cá nhân"
          : "Get personalized financial advice",
      href: "/app/assistant",
      icon: <MessageCircle className="w-5 h-5" />,
      color: "text-purple-500",
      bg: "bg-purple-50 dark:bg-purple-950/30",
    },
  ];

  return (
    <PageContainer
      title={language === "vi" ? "Trung tâm Trợ giúp" : "Help Center"}
      description={
        language === "vi"
          ? "Tìm câu trả lời cho các câu hỏi thường gặp"
          : "Find answers to common questions"
      }
    >
      <div className="max-w-5xl mx-auto space-y-8">
        {/* Hero Section with Search */}
        <div className="relative overflow-hidden rounded-2xl bg-gradient-to-br from-primary/10 via-primary/5 to-transparent p-8 md:p-10">
          <div className="absolute top-0 right-0 w-64 h-64 bg-primary/10 rounded-full blur-3xl -translate-y-1/2 translate-x-1/2" />
          <div className="relative">
            <div className="flex items-center gap-3 mb-4">
              <div className="w-12 h-12 rounded-xl bg-primary/10 flex items-center justify-center">
                <HelpCircle className="w-6 h-6 text-primary" />
              </div>
              <div>
                <h1 className="text-2xl md:text-3xl font-bold text-foreground">
                  {language === "vi" ? "Trung tâm Trợ giúp" : "Help Center"}
                </h1>
                <p className="text-muted-foreground">
                  {language === "vi"
                    ? "Tìm câu trả lời nhanh chóng"
                    : "Find answers quickly"}
                </p>
              </div>
            </div>

            {/* Search Bar */}
            <div className="relative max-w-xl mt-6">
              <Search className="absolute left-4 top-1/2 -translate-y-1/2 w-5 h-5 text-muted-foreground" />
              <Input
                type="text"
                placeholder={
                  language === "vi"
                    ? "Tìm kiếm câu hỏi..."
                    : "Search questions..."
                }
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="pl-12 pr-4 py-6 text-base rounded-xl border-border/50 bg-background/80 backdrop-blur-sm shadow-sm"
              />
            </div>
          </div>
        </div>

        {/* Quick Links */}
        <div>
          <h2 className="text-lg font-semibold text-foreground mb-4">
            {language === "vi" ? "Truy cập nhanh" : "Quick Links"}
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {quickLinks.map((link, index) => (
              <Link key={index} to={link.href}>
                <Card
                  className={cn(
                    "p-5 h-full transition-all duration-200 hover:shadow-lg hover:scale-[1.02] cursor-pointer group",
                    "border-border/50 hover:border-primary/30"
                  )}
                >
                  <div
                    className={cn(
                      "w-10 h-10 rounded-lg flex items-center justify-center mb-3",
                      link.bg
                    )}
                  >
                    <span className={link.color}>{link.icon}</span>
                  </div>
                  <h3 className="font-semibold text-foreground mb-1 group-hover:text-primary transition-colors">
                    {link.title}
                  </h3>
                  <p className="text-sm text-muted-foreground">{link.description}</p>
                  <div className="flex items-center gap-1 mt-3 text-primary text-sm font-medium opacity-0 group-hover:opacity-100 transition-opacity">
                    {language === "vi" ? "Truy cập" : "Go"}
                    <ArrowRight className="w-4 h-4" />
                  </div>
                </Card>
              </Link>
            ))}
          </div>
        </div>

        {/* FAQ Categories */}
        <div>
          <h2 className="text-lg font-semibold text-foreground mb-4">
            {language === "vi" ? "Câu hỏi thường gặp" : "Frequently Asked Questions"}
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {filteredCategories.map((category) => (
              <Card
                key={category.id}
                className="p-6 border-border/50 hover:shadow-md transition-shadow"
              >
                <div className="flex items-center gap-3 mb-5">
                  <div
                    className={cn(
                      "w-10 h-10 rounded-lg flex items-center justify-center text-white",
                      category.iconBg
                    )}
                  >
                    {category.icon}
                  </div>
                  <h3 className="text-base font-semibold text-foreground">
                    {category.title}
                  </h3>
                </div>
                <Accordion type="single" collapsible className="w-full">
                  {category.items.map((item, index) => (
                    <AccordionItem
                      key={index}
                      value={`${category.id}-${index}`}
                      className="border-b-0"
                    >
                      <AccordionTrigger className="text-left text-sm font-medium py-3 hover:text-primary hover:no-underline [&[data-state=open]]:text-primary">
                        {item.question}
                      </AccordionTrigger>
                      <AccordionContent className="text-sm text-muted-foreground pb-3 leading-relaxed">
                        {item.answer}
                      </AccordionContent>
                    </AccordionItem>
                  ))}
                </Accordion>
              </Card>
            ))}
          </div>
        </div>

        {/* Contact Support Card */}
        <Card className="p-8 bg-gradient-to-br from-primary/5 via-transparent to-primary/5 border-primary/20">
          <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-6">
            <div className="flex-1">
              <h3 className="text-xl font-semibold text-foreground mb-2">
                {language === "vi" ? "Vẫn cần hỗ trợ?" : "Still need help?"}
              </h3>
              <p className="text-muted-foreground mb-4">
                {language === "vi"
                  ? "Đội ngũ hỗ trợ của chúng tôi sẵn sàng giúp đỡ bạn với mọi câu hỏi hoặc vấn đề."
                  : "Our support team is here to assist you with any questions or issues."}
              </p>
              <div className="flex items-center gap-2 text-sm text-muted-foreground">
                <Clock className="w-4 h-4" />
                <span>
                  {language === "vi"
                    ? "Thường phản hồi trong vòng 24 giờ"
                    : "We typically respond within 24 hours"}
                </span>
              </div>
            </div>

            <div className="flex flex-col sm:flex-row gap-3">
              <a
                href="mailto:leanhquana3bff@gmail.com"
                className="inline-flex items-center justify-center gap-2 px-5 py-3 rounded-lg bg-primary text-primary-foreground font-medium hover:bg-primary/90 transition-colors"
              >
                <Mail className="w-4 h-4" />
                {language === "vi" ? "Gửi Email" : "Send Email"}
                <ExternalLink className="w-3 h-3" />
              </a>
              <a
                href="tel:0868196743"
                className="inline-flex items-center justify-center gap-2 px-5 py-3 rounded-lg border border-border bg-background font-medium hover:bg-muted transition-colors"
              >
                <Phone className="w-4 h-4" />
                0868 196 743
              </a>
            </div>
          </div>
        </Card>
      </div>
    </PageContainer>
  );
}
