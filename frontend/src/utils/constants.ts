export const EXPENSE_CATEGORIES = [
  { id: "96e0c823-fd11-4c9d-ab69-6688ba00cb62", name: "Ăn uống", icon: "🍜", key: "categories.foodDining" },
  { id: "88b61d1f-aaf5-484f-bd21-32ec06da580c", name: "Đi lại", icon: "🚗", key: "categories.transportation" },
  { id: "44613475-bcc9-4993-8954-c42f31435dd7", name: "Nhà ở", icon: "🏠", key: "categories.housing" },
  { id: "96d69ede-b4b7-49e6-ae3b-d5690da0399a", name: "Giáo dục", icon: "📚", key: "categories.education" },
  { id: "72d9af97-b459-422a-b050-c633d7b74cb8", name: "Gia đình", icon: "👨‍👩‍👧‍👦", key: "categories.family" },
  {
    id: "a3b4c5d6-e789-4992-8626-93534aa85ff7",
    name: "Tết & Lễ hội",
    icon: "🎊",
    key: "categories.tet",
  },
  { id: "86441807-87da-419b-a146-40f86885357f", name: "Y tế", icon: "⚕️", key: "categories.healthcare" },
  { id: "f7e5bf51-a904-43f1-8f42-624c7e7de48b", name: "Giải trí", icon: "🎮", key: "categories.entertainment" },
  { id: "c59576a0-599a-4d01-97f9-3475877ed378", name: "Mua sắm", icon: "🛒", key: "categories.shopping" },
  { id: "b1c2d3e4-f567-4992-8626-93534aa85ff8", name: "Khác", icon: "💰", key: "categories.other" },
];

export const INCOME_CATEGORIES = [
  { id: "b48435f5-356b-4992-8626-93534aa85ff2", name: "Lương", icon: "💼", key: "categories.salary" },
  { id: "a1b2c3d4-5678-4992-8626-93534aa85ff3", name: "Thưởng", icon: "🎁", key: "categories.bonus" },
  { id: "e3f4g5h6-7890-4992-8626-93534aa85ff4", name: "Đầu tư", icon: "📈", key: "categories.investment" },
  { id: "i7j8k9l0-1234-4992-8626-93534aa85ff5", name: "Kinh doanh", icon: "🏢", key: "categories.business" },
  { id: "m5n6o7p8-5678-4992-8626-93534aa85ff6", name: "Quà tặng", icon: "🎀", key: "categories.gift" },
  { id: "c7d8e9f0-6789-4992-8626-93534aa85ff9", name: "Khác", icon: "💰", key: "categories.other" },
];

export const ACCOUNT_TYPES = [
  { id: "cash", name: "Tiền mặt", icon: "💵", key: "accounts.cash" },
  { id: "bank", name: "Ngân hàng", icon: "🏦", key: "accounts.bank" },
  { id: "momo", name: "Ví MoMo", icon: "📱", key: "accounts.momo" },
  { id: "zalopay", name: "ZaloPay", icon: "💳", key: "accounts.zalopay" },
  { id: "other", name: "Khác", icon: "💰", key: "accounts.other" },
];

export const GOAL_CATEGORIES = [
  { id: "house", name: "Mua nhà", icon: "🏠", key: "goalCategories.house" },
  { id: "car", name: "Mua xe", icon: "🚗", key: "goalCategories.car" },
  { id: "education", name: "Giáo dục", icon: "🎓", key: "goalCategories.education" },
  { id: "emergency", name: "Quỹ dự phòng", icon: "🛡️", key: "goalCategories.emergency" },
  { id: "tet", name: "Quỹ Tết", icon: "🧧", key: "goalCategories.tet" },
  { id: "retirement", name: "Hưu trí", icon: "🏖️", key: "goalCategories.retirement" },
  { id: "other", name: "Khác", icon: "🎯", key: "goalCategories.other" },
];

export const AI_QUICK_ACTIONS = [
  "assistant.quickActions.spending",
  "assistant.quickActions.categoryAnalysis",
  "assistant.quickActions.remainingBudget",
  "assistant.quickActions.savingTips",
  "assistant.quickActions.financialPlan",
  "assistant.quickActions.investmentAdvice",
];

export const AI_CONTEXT_SUGGESTIONS: Record<string, string[]> = {
  high_spending: [
    "assistant.suggestions.highSpending.title",
    "assistant.suggestions.highSpending.cutSpending",
    "assistant.suggestions.highSpending.saveNextMonth",
  ],
  low_budget: [
    "assistant.suggestions.lowBudget.remaining",
    "assistant.suggestions.lowBudget.warning",
    "assistant.suggestions.lowBudget.adjust",
  ],
  no_budget: [
    "assistant.suggestions.noBudget.create",
    "assistant.suggestions.noBudget.newbie",
    "assistant.suggestions.noBudget.allocation",
  ],
  default: [
    "assistant.quickActions.spending",
    "assistant.quickActions.categoryAnalysis",
    "assistant.quickActions.remainingBudget",
    "assistant.quickActions.savingTips",
  ],
};
