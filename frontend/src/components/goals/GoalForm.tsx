import React, { useState } from 'react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Goal } from '@/services/goalService';
import { Car, Home, Plane, GraduationCap, Heart, Sparkles, Target } from 'lucide-react';
import { useTranslation } from "@/i18n";

interface GoalFormProps {
  goal?: Goal;
  onSubmit: (data: Partial<Goal>) => void;
  onCancel: () => void;
}

const GOAL_ICONS = [
  { value: 'car', label: 'Car', icon: Car },
  { value: 'house', label: 'House', icon: Home },
  { value: 'vacation', label: 'Vacation', icon: Plane },
  { value: 'education', label: 'Education', icon: GraduationCap },
  { value: 'wedding', label: 'Wedding', icon: Heart },
  { value: 'emergency', label: 'Emergency Fund', icon: Sparkles },
  { value: 'other', label: 'Other', icon: Target },
];

const GOAL_COLORS = [
  '#FF5733', '#33FF57', '#3357FF', '#FF33F5', '#F5FF33',
  '#33FFF5', '#FF8C33', '#8C33FF', '#33FF8C', '#FF3333'
];

export const GoalForm: React.FC<GoalFormProps> = ({ goal, onSubmit, onCancel }) => {
  const { t } = useTranslation();
  const [formData, setFormData] = useState<Partial<Goal>>({
    name: goal?.name || '',
    target_amount: goal?.target_amount || 0,
    current_amount: goal?.current_amount || 0,
    target_date: goal?.target_date || '',
    category: goal?.category || '',
    priority: goal?.priority || 'medium',
    icon: goal?.icon || 'other',
    color: goal?.color || '#3357FF',
  });

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    onSubmit(formData);
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <div>
        <Label htmlFor="name">{t('goals.form.nameLabel')}</Label>
        <Input
          id="name"
          value={formData.name}
          onChange={(e) => setFormData({ ...formData, name: e.target.value })}
          placeholder={t('goals.form.namePlaceholder')}
          required
        />
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <Label htmlFor="target_amount">{t('goals.form.amountLabel')}</Label>
          <Input
            id="target_amount"
            type="number"
            value={formData.target_amount}
            onChange={(e) => setFormData({ ...formData, target_amount: parseFloat(e.target.value) })}
            placeholder="0"
            required
          />
        </div>

        <div>
          <Label htmlFor="current_amount">{t('goals.form.currentAmountLabel')}</Label>
          <Input
            id="current_amount"
            type="number"
            value={formData.current_amount}
            onChange={(e) => setFormData({ ...formData, current_amount: parseFloat(e.target.value) })}
            placeholder="0"
          />
        </div>
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <Label htmlFor="target_date">{t('goals.form.targetDateLabel')}</Label>
          <Input
            id="target_date"
            type="date"
            value={formData.target_date}
            onChange={(e) => setFormData({ ...formData, target_date: e.target.value })}
          />
        </div>

        <div>
          <Label htmlFor="priority">{t('common.back').toLowerCase() === "quay lại" ? "Ưu tiên" : "Priority"}</Label>
          <Select
            value={formData.priority}
            onValueChange={(value) => setFormData({ ...formData, priority: value as 'high' | 'medium' | 'low' })}
          >
            <SelectTrigger>
              <SelectValue placeholder={t('common.back').toLowerCase() === "quay lại" ? "Chọn mức ưu tiên" : "Select priority"} />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="high">{t('common.back').toLowerCase() === "quay lại" ? "Cao" : "High"}</SelectItem>
              <SelectItem value="medium">{t('common.back').toLowerCase() === "quay lại" ? "Trung bình" : "Medium"}</SelectItem>
              <SelectItem value="low">{t('common.back').toLowerCase() === "quay lại" ? "Thấp" : "Low"}</SelectItem>
            </SelectContent>
          </Select>
        </div>
      </div>

      <div>
        <Label htmlFor="icon">Icon</Label>
        <div className="grid grid-cols-7 gap-2 mt-2">
          {GOAL_ICONS.map((iconOption) => {
            const IconComponent = iconOption.icon;
            return (
              <button
                key={iconOption.value}
                type="button"
                onClick={() => setFormData({ ...formData, icon: iconOption.value })}
                className={`p-3 rounded-lg border-2 transition-all ${
                  formData.icon === iconOption.value
                    ? 'border-primary bg-primary/10'
                    : 'border-muted hover:border-primary/50'
                }`}
                title={iconOption.label}
              >
                <IconComponent className="w-5 h-5 mx-auto" />
              </button>
            );
          })}
        </div>
      </div>

      <div>
        <Label htmlFor="color">{t('common.back').toLowerCase() === "quay lại" ? "Màu sắc" : "Color"}</Label>
        <div className="grid grid-cols-10 gap-2 mt-2">
          {GOAL_COLORS.map((colorOption) => (
            <button
              key={colorOption}
              type="button"
              onClick={() => setFormData({ ...formData, color: colorOption })}
              className={`w-8 h-8 rounded-full border-2 transition-all ${
                formData.color === colorOption
                  ? 'border-foreground scale-110'
                  : 'border-muted hover:scale-105'
              }`}
              style={{ backgroundColor: colorOption }}
              title={colorOption}
            />
          ))}
        </div>
      </div>

      <div>
        <Label htmlFor="category">{t('goals.form.categoryLabel')}</Label>
        <Input
          id="category"
          value={formData.category}
          onChange={(e) => setFormData({ ...formData, category: e.target.value })}
          placeholder={t('goals.form.categoryPlaceholder')}
        />
      </div>

      <div className="flex gap-2 pt-4">
        <Button type="submit" className="flex-1">
          {goal ? t('goals.form.update') : t('goals.form.submit')}
        </Button>
        <Button type="button" variant="outline" onClick={onCancel}>
          {t('common.cancel')}
        </Button>
      </div>
    </form>
  );
};

