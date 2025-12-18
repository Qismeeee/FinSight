import { useTranslation } from '@/i18n';

/**
 * Hook to get the current locale string based on user's language preference
 * @returns The locale string (e.g., 'vi-VN' or 'en-US')
 */
export const useLocale = (): string => {
  const { language } = useTranslation();
  return language === 'vi' ? 'vi-VN' : 'en-US';
};
