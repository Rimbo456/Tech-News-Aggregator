/**
 * API client dùng chung cho mọi service.
 *
 * - Chưa cấu hình backend: `NEXT_PUBLIC_API_URL` trống → `USE_MOCK_API = true`,
 *   các service trong `*.service.ts` trả dữ liệu mẫu từ `mock-data.ts`.
 * - Đã có backend: thêm `NEXT_PUBLIC_API_URL=https://...` vào `.env.local`
 *   rồi chạy lại dev server — không cần sửa code.
 */
const API_BASE_URL = (process.env.NEXT_PUBLIC_API_URL ?? "").replace(/\/$/, "");

export const USE_MOCK_API = API_BASE_URL.length === 0;

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export async function apiRequest<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: { Accept: "application/json", ...init?.headers },
  });

  if (!res.ok) {
    throw new ApiError(res.status, `API trả lỗi ${res.status} khi gọi ${path}`);
  }
  return (await res.json()) as T;
}