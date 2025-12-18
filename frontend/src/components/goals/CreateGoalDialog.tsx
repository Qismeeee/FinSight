import { useState } from "react";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription, DialogFooter } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

interface CreateGoalDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onSubmit: (goal: any) => void;
}

export function CreateGoalDialog({ open, onOpenChange, onSubmit }: CreateGoalDialogProps) {
  const [formData, setFormData] = useState({
    name: "",
    target_amount: "",
    monthly_target: "",
    target_date: "",
    category: "other",
  });

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    onSubmit({
      ...formData,
      target_amount: parseFloat(formData.target_amount),
      monthly_target: formData.monthly_target ? parseFloat(formData.monthly_target) : null,
      target_date: formData.target_date || null,
    });
    setFormData({
      name: "",
      target_amount: "",
      monthly_target: "",
      target_date: "",
      category: "other",
    });
    onOpenChange(false);
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-[500px]">
        <DialogHeader>
          <DialogTitle>Tạo mục tiêu tiết kiệm mới</DialogTitle>
          <DialogDescription>
            Tạo một mục tiêu tiết kiệm mới để theo dõi tiến độ của bạn
          </DialogDescription>
        </DialogHeader>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="name">Tên mục tiêu</Label>
            <Input
              id="name"
              placeholder="Ví dụ: Mua nhà, Du lịch..."
              value={formData.name}
              onChange={(e) => setFormData({ ...formData, name: e.target.value })}
              required
            />
          </div>

          <div className="space-y-2">
            <Label htmlFor="category">Danh mục</Label>
            <Select
              value={formData.category}
              onValueChange={(value) => setFormData({ ...formData, category: value })}
            >
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="house">Mua nhà</SelectItem>
                <SelectItem value="car">Mua xe</SelectItem>
                <SelectItem value="education">Giáo dục</SelectItem>
                <SelectItem value="emergency">Dự phòng</SelectItem>
                <SelectItem value="tet">Tết</SelectItem>
                <SelectItem value="other">Khác</SelectItem>
              </SelectContent>
            </Select>
          </div>

          <div className="space-y-2">
            <Label htmlFor="target_amount">Số tiền mục tiêu (VNĐ)</Label>
            <Input
              id="target_amount"
              type="number"
              placeholder="10000000"
              value={formData.target_amount}
              onChange={(e) => setFormData({ ...formData, target_amount: e.target.value })}
              required
            />
          </div>

          <div className="space-y-2">
            <Label htmlFor="monthly_target">Tiết kiệm mỗi tháng (tùy chọn)</Label>
            <Input
              id="monthly_target"
              type="number"
              placeholder="1000000"
              value={formData.monthly_target}
              onChange={(e) => setFormData({ ...formData, monthly_target: e.target.value })}
            />
          </div>

          <div className="space-y-2">
            <Label htmlFor="target_date">Hạn chót (tùy chọn)</Label>
            <Input
              id="target_date"
              type="date"
              value={formData.target_date}
              onChange={(e) => setFormData({ ...formData, target_date: e.target.value })}
            />
          </div>

          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
              Hủy
            </Button>
            <Button type="submit">Tạo mục tiêu</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}