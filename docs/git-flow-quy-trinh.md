# Quy Trình Git Flow Chuẩn Chuyên Nghiệp

## 1. Tổng Quan Mô Hình Nhánh

| Nhánh | Vai trò | Vòng đời |
|---|---|---|
| `main` | Code production, luôn ổn định, đã release | Vĩnh viễn |
| `develop` | Nhánh tích hợp, chứa code cho lần release kế tiếp | Vĩnh viễn |
| `feature/*` | Phát triển tính năng mới | Tạm thời, xoá sau khi merge |
| `release/*` | Chuẩn bị cho một bản release | Tạm thời, xoá sau khi merge |
| `hotfix/*` | Sửa lỗi khẩn cấp trên production | Tạm thời, xoá sau khi merge |
| `bugfix/*` | Sửa lỗi phát sinh trong quá trình phát triển (từ `develop`) | Tạm thời, xoá sau khi merge |

### Quy ước đặt tên nhánh feature (BẮT BUỘC)

```
feature/[tên-module]-[tên-tính-năng]
```

Ví dụ:
```
feature/data-pipeline-rss-scraper
feature/mobile-home-update-news-ui
```

Quy ước chung cho các loại nhánh khác:
```
release/x.y.z            → release/1.2.0
hotfix/[mo-ta-ngan]       → hotfix/fix-loi-thanh-toan
bugfix/[module]-[mo-ta]   → bugfix/auth-loi-token-het-han
```

---

## 2. Cài Đặt Ban Đầu

```bash
# Clone repository
git clone https://github.com/Rimbo456/Tech-News-Aggregator.git
cd tech-news-aggregator

# Pull và chuyển sang nhánh dev
git checkout main
git pull
git checkout develop

# (Tuỳ chọn) Cài git-flow extension để hỗ trợ thao tác nhanh
git flow init
```

---

## 3. Quy Trình Phát Triển Tính Năng (Feature Branch)

### Bước 1: Cập nhật develop mới nhất

```bash
git checkout develop
git pull origin develop
```

### Bước 2: Tạo nhánh feature theo đúng công thức

```bash
git checkout -b feature/auth-dang-nhap-google develop
```

> Nếu dùng git-flow extension:
> ```bash
> git flow feature start auth-dang-nhap-google
> ```

### Bước 3: Phát triển và commit code

```bash
git add .
git commit -m "feat(auth): thêm nút đăng nhập bằng Google"

# Commit tiếp theo trong quá trình phát triển
git add .
git commit -m "feat(auth): xử lý callback OAuth Google"
```

**Chuẩn commit message (Conventional Commits):**
```
feat(module): thêm tính năng mới
fix(module): sửa lỗi
refactor(module): tái cấu trúc code
docs(module): cập nhật tài liệu
test(module): thêm/sửa test
chore(module): công việc phụ trợ (cấu hình, build...)
```

### Bước 4: Đẩy nhánh feature lên remote thường xuyên

```bash
git push -u origin feature/auth-dang-nhap-google
```

### Bước 5: Đồng bộ với develop trong quá trình phát triển (tránh conflict lớn)

```bash
git checkout develop
git pull origin develop
git checkout feature/auth-dang-nhap-google
git rebase develop
# Nếu có conflict:
#   sửa conflict trong file
git add .
git rebase --continue

# Đẩy lại sau rebase (bắt buộc dùng force-with-lease vì lịch sử đã thay đổi)
git push --force-with-lease origin feature/auth-dang-nhap-google
```

### Bước 6: Tạo Pull Request / Merge Request

```bash
# Đảm bảo nhánh đã lên remote và cập nhật mới nhất
git push origin feature/auth-dang-nhap-google
```
- Tạo PR từ `feature/auth-dang-nhap-google` → `develop` trên GitHub/GitLab/Bitbucket.
- Yêu cầu ít nhất 1-2 reviewer phê duyệt.
- CI/CD phải pass (build, test, lint).

### Bước 7: Merge vào develop (sau khi PR được duyệt)

```bash
git checkout develop
git pull origin develop
git merge --no-ff feature/auth-dang-nhap-google -m "Merge feature/auth-dang-nhap-google into develop"
git push origin develop
```

> Khuyến nghị dùng `--no-ff` để giữ lại lịch sử rõ ràng của từng feature.

### Bước 8: Xoá nhánh feature sau khi merge

```bash
# Xoá nhánh local
git branch -d feature/auth-dang-nhap-google

# Xoá nhánh remote
git push origin --delete feature/auth-dang-nhap-google
```

---

## 4. Quy Trình Sửa Lỗi Trong Quá Trình Phát Triển (Bugfix Branch)

```bash
git checkout develop
git pull origin develop
git checkout -b bugfix/auth-loi-token-het-han develop

# Sửa lỗi và commit
git add .
git commit -m "fix(auth): sửa lỗi token hết hạn không tự refresh"

git push -u origin bugfix/auth-loi-token-het-han

# Tạo PR → develop, sau khi duyệt:
git checkout develop
git pull origin develop
git merge --no-ff bugfix/auth-loi-token-het-han -m "Merge bugfix/auth-loi-token-het-han into develop"
git push origin develop

git branch -d bugfix/auth-loi-token-het-han
git push origin --delete bugfix/auth-loi-token-het-han
```

---

## 5. Quy Trình Chuẩn Bị Release (Release Branch)

### Bước 1: Tạo nhánh release từ develop

```bash
git checkout develop
git pull origin develop
git checkout -b release/1.2.0 develop
```

> Với git-flow extension:
> ```bash
> git flow release start 1.2.0
> ```

### Bước 2: Cập nhật version, changelog, chỉ sửa lỗi nhỏ (không thêm tính năng mới)

```bash
# Ví dụ cập nhật version trong package.json, sau đó:
git add .
git commit -m "chore(release): cập nhật version lên 1.2.0"
```

### Bước 3: Đẩy nhánh release lên remote để test

```bash
git push -u origin release/1.2.0
```

### Bước 4: Merge vào main và gắn tag

```bash
git checkout main
git pull origin main
git merge --no-ff release/1.2.0 -m "Release 1.2.0"
git tag -a v1.2.0 -m "Phiên bản 1.2.0"
git push origin main
git push origin v1.2.0
```

### Bước 5: Merge ngược lại vào develop

```bash
git checkout develop
git pull origin develop
git merge --no-ff release/1.2.0 -m "Merge release/1.2.0 back into develop"
git push origin develop
```

### Bước 6: Xoá nhánh release

```bash
git branch -d release/1.2.0
git push origin --delete release/1.2.0
```

---

## 6. Quy Trình Xử Lý Lỗi Khẩn Cấp (Hotfix Branch)

### Bước 1: Tạo nhánh hotfix từ main

```bash
git checkout main
git pull origin main
git checkout -b hotfix/fix-loi-thanh-toan main
```

### Bước 2: Sửa lỗi và commit

```bash
git add .
git commit -m "fix(payment): sửa lỗi giao dịch bị trừ tiền 2 lần"
```

### Bước 3: Merge vào main, gắn tag và deploy ngay

```bash
git checkout main
git pull origin main
git merge --no-ff hotfix/fix-loi-thanh-toan -m "Hotfix: sửa lỗi giao dịch bị trừ tiền 2 lần"
git tag -a v1.2.1 -m "Hotfix 1.2.1"
git push origin main
git push origin v1.2.1
```

### Bước 4: Merge ngược lại vào develop

```bash
git checkout develop
git pull origin develop
git merge --no-ff hotfix/fix-loi-thanh-toan -m "Merge hotfix/fix-loi-thanh-toan into develop"
git push origin develop
```

### Bước 5: Xoá nhánh hotfix

```bash
git branch -d hotfix/fix-loi-thanh-toan
git push origin --delete hotfix/fix-loi-thanh-toan
```

---

## 7. Sơ Đồ Luồng Tổng Quát

```
main      ─────●────────────────────●───────────●──────────►
                \                  ▲ merge      ▲ merge (hotfix)
                 \  (release)     /             |
develop   ──●──●──●───●───●──●───●──────●───●───●───────────►
             \      \       ▲    /       \        \
              \      \      |   /         \        \
feature/A      ●──●──●──────┘               
                  (merge vào develop)

feature/B                ●──●──●───────────┘
                            (merge vào develop)
```

---

## 8. Quy Tắc Vàng Khi Làm Việc Với Git Flow

1. **Không bao giờ commit trực tiếp** vào `main` hoặc `develop`.
2. Luôn đặt tên nhánh feature đúng công thức: `feature/[module]-[tính-năng]`.
3. Luôn `pull`/`rebase` nhánh `develop` mới nhất trước khi tạo feature và trước khi tạo PR.
4. Dùng `--no-ff` khi merge để giữ lịch sử rõ ràng.
5. Mỗi PR nên nhỏ, tập trung vào một mục đích duy nhất, dễ review.
6. Viết commit message theo chuẩn Conventional Commits.
7. Xoá nhánh ngay sau khi merge để repo luôn gọn gàng.
8. `release/*` và `hotfix/*` chỉ chứa sửa lỗi nhỏ, **không thêm tính năng mới**.
9. Luôn gắn tag (`git tag`) cho mỗi lần release trên `main`.
10. CI/CD phải chạy pass (build + test + lint) trước khi được phép merge.

---

## 9. Bảng Lệnh Git Tham Khảo Nhanh

| Thao tác | Lệnh |
|---|---|
| Tạo nhánh feature | `git checkout -b feature/[module]-[ten-tinh-nang] develop` |
| Đẩy nhánh mới lên remote | `git push -u origin <ten-nhanh>` |
| Đồng bộ với develop | `git fetch && git rebase origin/develop` |
| Xem trạng thái | `git status` |
| Xem lịch sử commit | `git log --oneline --graph --all` |
| Merge không fast-forward | `git merge --no-ff <ten-nhanh>` |
| Gắn tag release | `git tag -a v1.2.0 -m "Release 1.2.0"` |
| Xoá nhánh local | `git branch -d <ten-nhanh>` |
| Xoá nhánh remote | `git push origin --delete <ten-nhanh>` |
| Huỷ commit cuối (giữ thay đổi) | `git reset --soft HEAD~1` |
| Xem diff trước khi commit | `git diff` |
