import { PageContainer } from "@/components/layout/PageContainer";
import { Card } from "@/components/ui/card";
import { getFamilyMembers } from "@/services/familyService";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Plus, Shield, Eye, Edit } from "lucide-react";

export default function Family() {
  const members = getFamilyMembers();

  const getPermissionIcon = (permission: string) => {
    switch (permission) {
      case 'admin': return <Shield className="w-4 h-4" />;
      case 'edit': return <Edit className="w-4 h-4" />;
      case 'view': return <Eye className="w-4 h-4" />;
      default: return null;
    }
  };

  const getPermissionLabel = (permission: string) => {
    switch (permission) {
      case 'admin': return 'Quản trị';
      case 'edit': return 'Xem & chỉnh sửa';
      case 'view': return 'Chỉ xem';
      default: return permission;
    }
  };

  const getPermissionVariant = (permission: string): "default" | "secondary" | "outline" => {
    switch (permission) {
      case 'admin': return 'default';
      case 'edit': return 'secondary';
      default: return 'outline';
    }
  };

  return (
    <PageContainer
      title="Quản lý gia đình"
      description="Quản lý thành viên và phân quyền"
      action={
        <Button className="bg-gradient-primary">
          <Plus className="w-4 h-4 mr-2" />
          Mời thành viên
        </Button>
      }
    >
      <Card className="p-6 mb-6">
        <h3 className="font-semibold mb-4">Thành viên gia đình</h3>
        <div className="space-y-4">
          {members.map((member) => (
            <div
              key={member.id}
              className="flex items-center justify-between p-4 rounded-lg border border-border hover:bg-muted/50 transition-colors"
            >
              <div className="flex items-center gap-4">
                <Avatar className="w-12 h-12">
                  <AvatarFallback className="bg-primary text-primary-foreground">
                    {member.name.charAt(0)}
                  </AvatarFallback>
                </Avatar>
                <div>
                  <p className="font-semibold">{member.name}</p>
                  <p className="text-sm text-muted-foreground">{member.role}</p>
                </div>
              </div>
              <div className="flex items-center gap-3">
                <Badge variant={getPermissionVariant(member.permission)}>
                  <span className="mr-1">{getPermissionIcon(member.permission)}</span>
                  {getPermissionLabel(member.permission)}
                </Badge>
                <Button variant="ghost" size="sm">
                  Chỉnh sửa
                </Button>
              </div>
            </div>
          ))}
        </div>
      </Card>

      <Card className="p-6">
        <h3 className="font-semibold mb-4">Thiết lập chia sẻ</h3>
        <div className="space-y-4">
          <div className="flex items-center justify-between py-3">
            <div>
              <p className="font-medium">Chia sẻ tổng quan tài sản</p>
              <p className="text-sm text-muted-foreground">
                Cho phép thành viên xem tổng thu nhập và chi tiêu
              </p>
            </div>
            <Button variant="outline" size="sm">Bật</Button>
          </div>
          <div className="flex items-center justify-between py-3 border-t">
            <div>
              <p className="font-medium">Chia sẻ chi tiết giao dịch</p>
              <p className="text-sm text-muted-foreground">
                Cho phép xem từng giao dịch cụ thể
              </p>
            </div>
            <Button variant="outline" size="sm">Tắt</Button>
          </div>
          <div className="flex items-center justify-between py-3 border-t">
            <div>
              <p className="font-medium">Chia sẻ mục tiêu</p>
              <p className="text-sm text-muted-foreground">
                Cho phép xem và theo dõi các mục tiêu tài chính chung
              </p>
            </div>
            <Button variant="outline" size="sm">Bật</Button>
          </div>
        </div>
      </Card>
    </PageContainer>
  );
}
