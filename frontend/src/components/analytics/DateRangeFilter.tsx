import { Button } from "@/components/ui/button";
import { Calendar } from "@/components/ui/calendar";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { cn } from "@/lib/utils";
import { format } from "date-fns";
import { vi } from "date-fns/locale";
import { Calendar as CalendarIcon } from "lucide-react";
import { DateRange } from "react-day-picker";

interface DateRangeFilterProps {
  dateRange: DateRange | undefined;
  onDateRangeChange: (range: DateRange | undefined) => void;
  presetValue: string;
  onPresetChange: (preset: string) => void;
}

export function DateRangeFilter({
  dateRange,
  onDateRangeChange,
  presetValue,
  onPresetChange,
}: DateRangeFilterProps) {
  const presets = [
    { label: "Tuần này", value: "week" },
    { label: "Tháng này", value: "month" },
    { label: "Quý này", value: "quarter" },
    { label: "Năm nay", value: "year" },
    { label: "Tùy chỉnh", value: "custom" },
  ];

  return (
    <div className="flex flex-col sm:flex-row gap-2">
      <div className="flex gap-2 flex-wrap">
        {presets.map((preset) => (
          <Button
            key={preset.value}
            variant={presetValue === preset.value ? "default" : "outline"}
            size="sm"
            onClick={() => onPresetChange(preset.value)}
          >
            {preset.label}
          </Button>
        ))}
      </div>

      {presetValue === "custom" && (
        <Popover>
          <PopoverTrigger asChild>
            <Button
              variant="outline"
              size="sm"
              className={cn(
                "justify-start text-left font-normal",
                !dateRange && "text-muted-foreground"
              )}
            >
              <CalendarIcon className="mr-2 h-4 w-4" />
              {dateRange?.from ? (
                dateRange.to ? (
                  <>
                    {format(dateRange.from, "dd/MM/yyyy", { locale: vi })} -{" "}
                    {format(dateRange.to, "dd/MM/yyyy", { locale: vi })}
                  </>
                ) : (
                  format(dateRange.from, "dd/MM/yyyy", { locale: vi })
                )
              ) : (
                <span>Chọn khoảng thời gian</span>
              )}
            </Button>
          </PopoverTrigger>
          <PopoverContent className="w-auto p-0" align="start">
            <Calendar
              initialFocus
              mode="range"
              defaultMonth={dateRange?.from}
              selected={dateRange}
              onSelect={onDateRangeChange}
              numberOfMonths={2}
              locale={vi}
              className="pointer-events-auto"
            />
          </PopoverContent>
        </Popover>
      )}
    </div>
  );
}
