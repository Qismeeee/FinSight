// Prefer dedicated auth API base URL (where subscription plans live),
// fall back to generic API base and finally local auth-service port.
// Use dedicated AUTH base URL if provided, otherwise default directly to auth-service port.
// We intentionally do NOT fall back to generic API base (which usually points to orchestrator:8000)
// because subscriptions live in the auth service.
const AUTH_BASE_URL =
  import.meta.env.VITE_AUTH_API_BASE_URL || "http://localhost:8001";

const API_BASE_URL = `${AUTH_BASE_URL}/api/v1/subscriptions`;

export interface SubscriptionPlan {
  code: string;
  name: string;
  price_monthly: number;
  currency: string;
  period: string;
  description: string;
  features: string[];
  cta: string;
  popular: boolean;
  sort_order: number;
  badge_note?: string | null;
}

function getErrorMessage(error: any, defaultMessage: string): string {
  if (typeof error === "string") return error;
  if (error?.detail) {
    if (typeof error.detail === "string") return error.detail;
    if (error.detail.message) return error.detail.message;
    if (error.detail.error) return error.detail.error;
  }
  if (error?.message) return error.message;
  return defaultMessage;
}

export const subscriptionService = {
  async getPlans(): Promise<SubscriptionPlan[]> {
    const response = await fetch(`${API_BASE_URL}/plans`);

    if (!response.ok) {
      let errorMessage = "Failed to load subscription plans";
      try {
        const error = await response.json();
        errorMessage = getErrorMessage(error, errorMessage);
      } catch {
        // ignore parse error, keep default message
      }
      throw new Error(errorMessage);
    }

    const plans: SubscriptionPlan[] = await response.json();
    // Ensure stable order by sort_order from backend
    return [...plans].sort((a, b) => a.sort_order - b.sort_order);
  },
};


