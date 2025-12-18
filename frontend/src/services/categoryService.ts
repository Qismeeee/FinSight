import { API_BASE_URL, apiRequest } from "@/utils/api";

export interface Category {
  id: string;
  name: string;
  icon?: string | null;
  color?: string | null;
  category_type?: string; // "expense" | "income"
  is_system_category: boolean;
  created_at: string;
}

export const getCategories = async (params?: {
  include_system?: boolean;
}): Promise<Category[]> => {
  const queryParams = new URLSearchParams();
  if (typeof params?.include_system === "boolean") {
    queryParams.append("include_system", String(params.include_system));
  }

  const url = `${API_BASE_URL}/categories${
    queryParams.toString() ? `?${queryParams.toString()}` : ""
  }`;
  return apiRequest<Category[]>(url);
};


