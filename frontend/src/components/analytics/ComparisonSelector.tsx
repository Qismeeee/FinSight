import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { Label } from "@/components/ui/label";

interface ComparisonSelectorProps {
  enabled: boolean;
  onEnabledChange: (enabled: boolean) => void;
  compareWith: string;
  onCompareWithChange: (value: string) => void;
}

export function ComparisonSelector({
  enabled,
  onEnabledChange,
  compareWith,
  onCompareWithChange,
}: ComparisonSelectorProps) {
  return (
    <div className="flex flex-col sm:flex-row items-start sm:items-center gap-4 p-4 border rounded-lg bg-card">
      <div className="flex items-center gap-2">
        <Switch
          id="comparison-mode"
          checked={enabled}
          onCheckedChange={onEnabledChange}
        />
        <Label htmlFor="comparison-mode" className="cursor-pointer">
          So sánh với
        </Label>
      </div>

      {enabled && (
        <Select value={compareWith} onValueChange={onCompareWithChange}>
          <SelectTrigger className="w-[200px]">
            <SelectValue placeholder="Chọn kỳ so sánh" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="previous-period">Kỳ trước</SelectItem>
            <SelectItem value="previous-month">Tháng trước</SelectItem>
            <SelectItem value="previous-quarter">Quý trước</SelectItem>
            <SelectItem value="previous-year">Năm trước</SelectItem>
          </SelectContent>
        </Select>
      )}
    </div>
  );
}
