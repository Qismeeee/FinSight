import { Outlet, Link } from "react-router-dom";

export function AuthLayout() {
  return (
    <div className="min-h-screen bg-background flex items-center justify-center p-4">
      <div className="w-full max-w-md">
        <div className="text-center mb-8">
          <Link to="/" className="inline-block">
            <h1 className="text-3xl font-bold text-foreground">
              FinSight
            </h1>
          </Link>
          <p className="text-sm text-muted-foreground mt-2">
            Tài chính thông minh cho gia đình Việt
          </p>
        </div>

        <div className="bg-card rounded-2xl shadow-card p-6 sm:p-8 border border-border">
          <Outlet />
        </div>

        <p className="text-center text-sm text-muted-foreground mt-6">
          Bằng việc tiếp tục, bạn đồng ý với{" "}
          <a href="#" className="text-primary hover:underline">Điều khoản</a>
          {" "}và{" "}
          <a href="#" className="text-primary hover:underline">Chính sách bảo mật</a>
        </p>
      </div>
    </div>
  );
}
