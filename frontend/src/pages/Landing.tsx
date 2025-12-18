import { Link } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { 
  Sparkles, 
  Users, 
  Target,
  MessageSquare,
  ArrowRight,
  UserCheck,
  Wallet,
  Star,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion";
import { subscriptionService, type SubscriptionPlan } from "@/services/subscriptionService";

export default function Landing() {
  const featuresRef = useRef<HTMLDivElement>(null);
  const pricingRef = useRef<HTMLDivElement>(null);
  const [pricing, setPricing] = useState<SubscriptionPlan[]>([]);
  const [isLoadingPlans, setIsLoadingPlans] = useState<boolean>(false);
  const [plansError, setPlansError] = useState<string | null>(null);

  useEffect(() => {
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.remove("opacity-0");
            entry.target.classList.add("animate-fade-in");
            observer.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.1 }
    );

    const featureCards = featuresRef.current?.querySelectorAll(".feature-card");
    featureCards?.forEach((card) => observer.observe(card));

    const pricingCards = pricingRef.current?.querySelectorAll(".pricing-card");
    pricingCards?.forEach((card) => observer.observe(card));

    return () => observer.disconnect();
  }, []);

  // Load subscription plans from backend (single source of truth, no hardcode)
  useEffect(() => {
    let isMounted = true;
    setIsLoadingPlans(true);
    setPlansError(null);

    subscriptionService
      .getPlans()
      .then((plans) => {
        if (!isMounted) return;
        setPricing(plans);
      })
      .catch((error: unknown) => {
        if (!isMounted) return;
        const message =
          error instanceof Error ? error.message : "Không thể tải danh sách gói dịch vụ";
        setPlansError(message);
      })
      .finally(() => {
        if (!isMounted) return;
        setIsLoadingPlans(false);
      });

    return () => {
      isMounted = false;
    };
  }, []);

  const features = [
    {
      icon: <Users className="w-8 h-8" />,
      title: "Thiết kế cho gia đình Việt",
      description: "Quản lý tài chính đa thế hệ với phân quyền rõ ràng, phù hợp với cấu trúc gia đình Việt.",
    },
    {
      icon: <Sparkles className="w-8 h-8" />,
      title: "Chuẩn bị Tết & lễ hội dễ dàng",
      description: "Lập kế hoạch tài chính cho Tết, lễ hội và các dịp quan trọng trong năm.",
    },
    {
      icon: <MessageSquare className="w-8 h-8" />,
      title: "AI tư vấn tài chính 24/7",
      description: "Trợ lý AI hiểu tiếng Việt, tư vấn ngân sách, tiết kiệm và đầu tư phù hợp.",
    },
    {
      icon: <Target className="w-8 h-8" />,
      title: "Mục tiêu rõ ràng",
      description: "Theo dõi tiến độ mua nhà, xe, giáo dục con cái và các mục tiêu quan trọng.",
    },
  ];

  const stats = [
    { icon: <UserCheck className="w-5 h-5" />, value: "10K+", label: "Gia đình đang sử dụng" },
    { icon: <Wallet className="w-5 h-5" />, value: "50 tỷ+", label: "Tổng tài sản quản lý" },
    { icon: <Star className="w-5 h-5" fill="#fbbf24" />, value: "4.8/5", label: "Đánh giá trung bình" },
  ];

  const formatPrice = (plan: SubscriptionPlan): string => {
    if (plan.price_monthly === 0) return "0đ";
    try {
      return plan.price_monthly.toLocaleString("vi-VN") + "đ";
    } catch {
      return `${plan.price_monthly}đ`;
    }
  };

  const faqs = [
    {
      question: "FinSight có miễn phí không?",
      answer: "FinSight cung cấp gói miễn phí với đầy đủ tính năng cơ bản để quản lý tài chính cá nhân và gia đình. Các gói Pro và Business cung cấp thêm tính năng nâng cao và không giới hạn số lượng giao dịch."
    },
    {
      question: "Dữ liệu của tôi có an toàn không?",
      answer: "Chúng tôi sử dụng mã hóa chuẩn ngân hàng (256-bit SSL) để bảo vệ toàn bộ dữ liệu của bạn. Dữ liệu được lưu trữ trên các máy chủ an toàn và tuân thủ các tiêu chuẩn bảo mật quốc tế."
    },
    {
      question: "Tôi có thể sử dụng FinSight cho cả gia đình không?",
      answer: "Có, FinSight được thiết kế đặc biệt cho gia đình Việt với tính năng quản lý đa thành viên, phân quyền rõ ràng và theo dõi chi tiêu chung của cả gia đình."
    },
    {
      question: "FinSight có kết nối với ngân hàng không?",
      answer: "Hiện tại FinSight hỗ trợ nhập liệu thủ công và import từ file Excel. Tính năng kết nối trực tiếp với ngân hàng đang được phát triển và sẽ ra mắt trong thời gian tới."
    },
    {
      question: "Tôi có thể xuất báo cáo không?",
      answer: "Có, bạn có thể xuất báo cáo tài chính chi tiết theo tháng, quý, năm dưới dạng PDF hoặc Excel để lưu trữ hoặc chia sẻ với các thành viên trong gia đình."
    },
    {
      question: "AI trợ lý hoạt động như thế nào?",
      answer: "AI trợ lý của FinSight phân tích thói quen chi tiêu của bạn và đưa ra các gợi ý tiết kiệm, cảnh báo chi tiêu vượt ngân sách, và tư vấn kế hoạch tài chính phù hợp với mục tiêu của bạn."
    }
  ];

  return (
    <div className="flex flex-col">
      {/* Hero Section */}
      <section className="relative py-20 sm:py-32 bg-slate-50">
        <div className="container mx-auto px-4">
          <div className="max-w-3xl mx-auto text-center animate-fade-in">
            <h1 className="text-4xl sm:text-5xl lg:text-6xl font-bold text-foreground mb-6 leading-tight animate-fade-in">
              Tương lai tài chính cho{" "}
              <span className="bg-gradient-to-r from-primary via-blue-500 to-secondary bg-clip-text text-transparent animate-pulse-slow">
                gia đình Việt
              </span>
            </h1>
            <p className="text-lg text-gray-600 mb-8 max-w-2xl mx-auto leading-relaxed animate-slide-right">
              Quản lý tài chính thông minh với trợ lý AI, theo dõi chi tiêu, lập ngân sách và 
              chuẩn bị cho những kế hoạch quan trọng - tất cả trên một nền tảng.
            </p>
            
            {/* CTA Buttons */}
            <div className="flex flex-col sm:flex-row gap-4 justify-center mb-8 animate-scale-in">
              <Button asChild size="lg" className="bg-gradient-primary text-base group hover:scale-105 transition-transform duration-300 shadow-lg hover:shadow-xl animate-bounce-in">
                <Link to="/auth/register">
                  Bắt đầu miễn phí
                  <ArrowRight className="ml-2 w-4 h-4 group-hover:translate-x-1 transition-transform" />
                </Link>
              </Button>
              <Button asChild variant="outline" size="lg" className="text-base bg-white hover:scale-105 transition-transform duration-300 border-2 hover:border-primary hover:bg-primary/5 animate-stagger-1">
                <Link to="/app/dashboard">Xem demo</Link>
              </Button>
            </div>

            {/* Stats */}
            <div className="grid grid-cols-3 gap-6 pt-8 max-w-2xl mx-auto">
              {stats.map((stat, i) => (
                <div key={i} className="flex flex-col gap-2">
                  <div className="flex items-center justify-center gap-2">
                    <div className="text-primary">{stat.icon}</div>
                    <div className="text-2xl sm:text-3xl font-bold text-primary">
                      {stat.value}
                    </div>
                  </div>
                  <div className="text-xs sm:text-sm text-gray-500">
                    {stat.label}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* Features Section */}
      <section id="features" className="py-20 bg-white relative" ref={featuresRef}>
        <div className="absolute top-0 left-0 right-0 h-1 bg-gradient-to-r from-transparent via-primary to-transparent"></div>
        <div className="container mx-auto px-4">
          <div className="text-center mb-16 animate-fade-in">
            <h2 className="text-3xl sm:text-4xl font-bold text-foreground mb-4">
              Giải pháp tài chính cho người Việt
            </h2>
            <p className="text-gray-600 max-w-2xl mx-auto">
              FinSight được thiết kế đặc biệt cho gia đình Việt với những tính năng 
              phù hợp với văn hóa và thói quen quản lý tài chính của chúng ta.
            </p>
          </div>

          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-6">
            {features.map((feature, i) => (
              <Card key={i} className={`feature-card p-6 hover:shadow-xl transition-all hover:-translate-y-2 bg-white hover:border-primary/30 border-2 border-transparent animate-slide-left ${i === 0 ? 'animate-stagger-1' : i === 1 ? 'animate-stagger-2' : i === 2 ? 'animate-stagger-3' : 'animate-stagger-4'}`}>
                <div className="text-primary mb-4 transition-transform duration-300 hover:scale-110">{feature.icon}</div>
                <h3 className="font-bold text-lg mb-2 text-gray-900">{feature.title}</h3>
                <p className="text-sm text-gray-600 leading-relaxed">{feature.description}</p>
              </Card>
            ))}
          </div>
        </div>
      </section>

      {/* Preview Section */}
      <section className="py-20 bg-slate-50 relative">
        <div className="absolute top-0 left-0 right-0 h-px bg-gradient-to-r from-transparent via-gray-300 to-transparent"></div>
        <div className="absolute top-0 left-1/2 -translate-x-1/2 w-32 h-32 bg-primary/5 rounded-full blur-3xl"></div>
        <div className="container mx-auto px-4 relative z-10">
          <div className="text-center mb-12">
            <h2 className="text-3xl sm:text-4xl font-bold text-foreground mb-4">
              Trải nghiệm FinSight
            </h2>
            <p className="text-gray-600 max-w-2xl mx-auto">
              Giao diện trực quan, dễ sử dụng với đầy đủ tính năng quản lý tài chính
            </p>
          </div>

          <div className="grid md:grid-cols-3 gap-6 max-w-5xl mx-auto">
            <Card className="p-6 bg-white hover:shadow-lg transition-shadow">
              <div className="text-3xl mb-3">📊</div>
              <h3 className="font-semibold mb-2">Dashboard tổng quan</h3>
              <p className="text-sm text-gray-600">
                Theo dõi tình hình tài chính tổng thể với biểu đồ và insights thông minh
              </p>
            </Card>

            <Card className="p-6 bg-white hover:shadow-lg transition-shadow">
              <div className="text-3xl mb-3">💰</div>
              <h3 className="font-semibold mb-2">Ngân sách & mục tiêu</h3>
              <p className="text-sm text-gray-600">
                Lập ngân sách chi tiết và theo dõi tiến độ đạt mục tiêu tài chính
              </p>
            </Card>

            <Card className="p-6 bg-white hover:shadow-lg transition-shadow">
              <div className="text-3xl mb-3">🤖</div>
              <h3 className="font-semibold mb-2">Trợ lý AI</h3>
              <p className="text-sm text-gray-600">
                Nhận tư vấn tài chính cá nhân hoá từ AI hiểu tiếng Việt
              </p>
            </Card>
          </div>
        </div>
      </section>

      {/* Pricing Section */}
      <section id="pricing" className="py-20 bg-white relative" ref={pricingRef}>
        {/* Decorative Elements */}
        <div className="absolute top-0 left-0 right-0 h-1 bg-gradient-to-r from-transparent via-primary to-transparent"></div>
        <div className="absolute top-20 left-10 w-72 h-72 bg-primary/5 rounded-full blur-3xl"></div>
        <div className="absolute bottom-20 right-10 w-96 h-96 bg-secondary/5 rounded-full blur-3xl"></div>
        
        <div className="container mx-auto px-4 relative z-10">
          <div className="text-center mb-12">
            <h2 className="text-3xl sm:text-4xl font-bold text-foreground mb-4">
              Chọn gói phù hợp với bạn
            </h2>
            <p className="text-gray-600 max-w-2xl mx-auto">
              Linh hoạt từ cá nhân đến doanh nghiệp, bắt đầu miễn phí ngay hôm nay
            </p>
          </div>

          {plansError && (
            <p className="text-center text-sm text-red-500 mb-6">
              {plansError}
            </p>
          )}

          <div className="grid md:grid-cols-3 gap-8 max-w-6xl mx-auto items-stretch">
            {isLoadingPlans && pricing.length === 0 && (
              <>
                {[1, 2, 3].map((i) => (
                  <Card
                    key={`skeleton-${i}`}
                    className="pricing-card p-8 bg-white rounded-2xl flex flex-col h-full border shadow-sm animate-pulse"
                  >
                    <div className="h-6 w-24 bg-slate-200 rounded mb-4" />
                    <div className="h-4 w-40 bg-slate-200 rounded mb-6" />
                    <div className="h-10 w-32 bg-slate-200 rounded mb-6" />
                    <ul className="space-y-3 mb-6">
                      {[1, 2, 3, 4].map((f) => (
                        <li key={f} className="h-3 w-full bg-slate-200 rounded" />
                      ))}
                    </ul>
                    <div className="mt-auto">
                      <div className="h-10 w-full bg-slate-200 rounded" />
                    </div>
                  </Card>
                ))}
              </>
            )}

            {pricing.map((plan, i) => (
              <Card 
                key={i} 
                className={`pricing-card p-8 bg-white rounded-2xl flex flex-col h-full transition-all duration-300 relative !overflow-visible ${
                  plan.popular
                    ? "border-2 border-primary shadow-xl"
                    : "border border-slate-200 shadow-sm"
                } hover:shadow-2xl hover:-translate-y-2`}
              >
                {plan.popular && (
                  <div className="pointer-events-none absolute -top-5 left-1/2 -translate-x-1/2 z-20 bg-gradient-primary text-white px-6 py-1.5 rounded-full text-sm font-semibold shadow-lg">
                    🔥 Phổ biến nhất
                  </div>
                )}
                
                <div className="text-center mb-6">
                  <h3 className="text-2xl font-bold text-foreground mb-2">{plan.name}</h3>
                  <p className="text-sm text-gray-600 mb-6 min-h-[40px]">{plan.description}</p>
                  <div className="flex items-end justify-center gap-1 mb-2">
                    <span className="text-5xl font-bold text-primary">{formatPrice(plan)}</span>
                    <span className="text-gray-500 mb-2">{plan.period}</span>
                  </div>
                </div>

                <ul className="space-y-4 mb-8 min-h-[220px] flex-1">
                  {plan.features.map((feature, idx) => (
                    <li key={idx} className="flex items-start gap-3 text-sm">
                      <span className="text-primary mt-0.5 flex-shrink-0 w-5 h-5 rounded-full bg-primary/10 flex items-center justify-center text-xs font-bold">✓</span>
                      <span className="text-gray-700 leading-relaxed">{feature}</span>
                    </li>
                  ))}
                </ul>

                <div className="mt-auto">
                <Button 
                  asChild 
                  size="lg"
                  className={`w-full ${plan.popular ? "bg-gradient-primary shadow-lg hover:shadow-xl" : ""}`}
                  variant={plan.popular ? "default" : "outline"}
                >
                    <Link to={`/auth/register?plan=${plan.code}`}>{plan.cta}</Link>
                </Button>
                </div>

                {plan.badge_note && (
                  <p className="text-center text-xs text-gray-500 mt-4">
                    {plan.badge_note}
                  </p>
                )}
              </Card>
            ))}
          </div>

          {/* Money Back Guarantee */}
          <div className="text-center mt-12 pt-8 border-t border-gray-200 max-w-3xl mx-auto">
            <p className="text-sm text-gray-600 mb-2">
              💯 <span className="font-semibold">Đảm bảo hoàn tiền 30 ngày</span>
            </p>
            <p className="text-xs text-gray-500">
              Không hài lòng? Chúng tôi hoàn lại 100% chi phí, không cần lý do
            </p>
          </div>
        </div>
      </section>

      {/* FAQ Section */}
      <section id="faq" className="py-20 bg-slate-50 relative">
        <div className="absolute top-0 left-0 right-0 h-px bg-gradient-to-r from-transparent via-gray-300 to-transparent"></div>
        <div className="absolute inset-0 bg-[radial-gradient(circle_at_30%_50%,rgba(59,130,246,0.03),transparent_50%)]"></div>
        <div className="container mx-auto px-4 relative z-10">
          <div className="text-center mb-12">
            <h2 className="text-3xl sm:text-4xl font-bold text-foreground mb-4">
              Câu hỏi thường gặp
            </h2>
            <p className="text-gray-600 max-w-2xl mx-auto">
              Tìm câu trả lời cho những thắc mắc phổ biến về FinSight
            </p>
          </div>

          <div className="max-w-3xl mx-auto">
            <Accordion type="single" collapsible className="space-y-4">
              {faqs.map((faq, i) => (
                <AccordionItem key={i} value={`item-${i}`} className="border rounded-lg px-6 bg-slate-50">
                  <AccordionTrigger className="text-left font-semibold hover:no-underline">
                    {faq.question}
                  </AccordionTrigger>
                  <AccordionContent className="text-gray-600 leading-relaxed">
                    {faq.answer}
                  </AccordionContent>
                </AccordionItem>
              ))}
            </Accordion>
          </div>
        </div>
      </section>

      {/* CTA Section */}
      <section className="py-20 bg-gradient-to-br from-primary to-primary/90 text-primary-foreground relative overflow-hidden">
        <div className="absolute top-0 left-0 right-0 h-1 bg-gradient-to-r from-transparent via-white/50 to-transparent"></div>
        <div className="absolute inset-0 bg-[radial-gradient(circle_at_70%_30%,rgba(255,255,255,0.1),transparent_50%)]"></div>
        <div className="container mx-auto px-4 text-center relative z-10">
          <h2 className="text-3xl sm:text-4xl font-bold mb-4">
            Bắt đầu hành trình tài chính thông minh
          </h2>
          <p className="text-lg mb-8 opacity-95 max-w-2xl mx-auto">
            Tham gia cùng hàng ngàn gia đình Việt đang xây dựng tương lai tài chính vững chắc
          </p>
          <Button asChild size="lg" variant="secondary" className="text-base shadow-lg hover:shadow-xl">
            <Link to="/auth/register">Đăng ký ngay - Miễn phí</Link>
          </Button>
        </div>
      </section>
    </div>
  );
}
