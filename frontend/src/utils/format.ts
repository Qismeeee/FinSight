/**
 * Safely parses a number value, handling null, undefined, and string inputs
 * @param value - The value to parse as a number
 * @param defaultValue - The default value to return if parsing fails (default: 0)
 * @returns The parsed number or the default value
 */
export const safeParseNumber = (value: unknown, defaultValue = 0): number => {
  if (value === null || value === undefined) return defaultValue;
  const num = typeof value === 'string' ? Number.parseFloat(value) : Number(value);
  return Number.isNaN(num) ? defaultValue : num;
};

/**
 * Formats a number as currency based on locale & currency code.
 * Default currency = VND for all locales to avoid accidental USD display.
 * Pass currency from user profile/settings when available.
 */
export const formatCurrency = (
  amount: number,
  locale = 'vi-VN',
  currency = 'VND'
): string => {
  const safeAmount = safeParseNumber(amount, 0);
  return new Intl.NumberFormat(locale, {
    style: "currency",
    currency,
    currencyDisplay: "symbol",
    maximumFractionDigits: 0,
  }).format(safeAmount);
};

/**
 * Formats a date based on locale
 * @param date - The date to format
 * @param locale - The locale string (e.g., 'vi-VN', 'en-US')
 * @returns Formatted date string or 'N/A'
 */
export const formatDate = (date: string | Date | null, locale = 'vi-VN'): string => {
  if (!date) return "N/A";
  const dateObj = typeof date === "string" ? new Date(date) : date;
  if (Number.isNaN(dateObj.getTime())) {
    console.error("Invalid date:", date);
    return "N/A";
  }
  return new Intl.DateTimeFormat(locale, {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  }).format(dateObj);
};

/**
 * Formats a date and time based on locale
 * @param date - The date to format
 * @param locale - The locale string (e.g., 'vi-VN', 'en-US')
 * @returns Formatted date-time string or 'N/A'
 */
export const formatDateTime = (date: string | Date | null, locale = 'vi-VN'): string => {
  if (!date) return "N/A";
  const dateObj = typeof date === "string" ? new Date(date) : date;
  if (Number.isNaN(dateObj.getTime())) {
    console.error("Invalid date:", date);
    return "N/A";
  }
  return new Intl.DateTimeFormat(locale, {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(dateObj);
};

/**
 * Gets a greeting based on time of day and locale
 * @param locale - The locale string (e.g., 'vi-VN', 'en-US')
 * @returns Localized greeting string
 */
export const getGreeting = (locale = 'vi-VN'): string => {
  const hour = new Date().getHours();
  const isVietnamese = locale === 'vi-VN';

  if (hour < 12) return isVietnamese ? "Chào buổi sáng" : "Good morning";
  if (hour < 18) return isVietnamese ? "Chào buổi chiều" : "Good afternoon";
  return isVietnamese ? "Chào buổi tối" : "Good evening";
};

/**
 * Gets the day of week based on locale
 * @param locale - The locale string (e.g., 'vi-VN', 'en-US')
 * @returns Localized day of week string
 */
export const getDayOfWeek = (locale = 'vi-VN'): string => {
  const date = new Date();
  return new Intl.DateTimeFormat(locale, { weekday: 'long' }).format(date);
};

/**
 * Gets today's date string with day of week
 * @param locale - The locale string (e.g., 'vi-VN', 'en-US')
 * @returns Formatted today string
 */
export const getTodayString = (locale = 'vi-VN'): string => {
  const date = new Date();
  return `${getDayOfWeek(locale)}, ${formatDate(date.toISOString(), locale)}`;
};
