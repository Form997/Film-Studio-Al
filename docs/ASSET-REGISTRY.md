# Asset Registry — sổ đăng bộ tư liệu

## Mục đích và ranh giới
Registry lưu metadata về nguồn, người tạo, chủ thể quyền, giấy phép, phạm vi sử dụng và lịch sử xét duyệt. **Việc đăng ký hoặc kiểm tra metadata không tự chứng minh bản quyền, tính hợp lệ của giấy phép, hay chất lượng nội dung.** Chủ Studio cần đối chiếu chứng từ/điều khoản nguồn trước khi phê duyệt.

## Schema 1.0
- `asset_id`: UUID; `asset_type`: font/script/character/logo/image/video/audio/ai_model/dataset/plugin/other.
- `creator`, `rights_holder`, `source_uri`, `license_id`, `license_text_uri`, `allowed_scopes`, `proof_reference`, `notes`.
- `review_status`: unverified → pending / approved / rejected / revoked.
- `verified_by`, `verified_at`, timestamps.
- `audit_log`: event UUID, timestamp, actor, event, asset ID, transition details.

## API
- `GET /api/assets` — danh sách metadata.
- `GET /api/assets/audit` — lịch sử sự kiện.
- `POST /api/assets` — đăng ký mới, bắt đầu ở trạng thái unverified.
- `PUT /api/assets/{asset_id}/review` — chủ Studio cập nhật xét duyệt.
- POST/PUT yêu cầu `STUDIO_TOKEN` cấu hình và gửi header `X-Studio-Token`.

Registry lưu tại `STUDIO_HOME/assets-registry.json`, ghi file nguyên tử (temp file + replace), phù hợp ứng dụng local-first một người dùng; chưa có cơ chế khóa đa tiến trình hoặc chia sẻ multi-user.

## Chưa được tuyên bố hoàn tất
Bản nền này chưa tích hợp việc chọn asset ID trong scene/font/model flows và chưa chặn export theo trạng thái approved. Vì vậy, phê duyệt trong registry hiện là hồ sơ xét duyệt, không phải cổng enforcement của toàn pipeline. Cần bước kế tiếp: gắn asset IDs vào project/scene và buộc pipeline/assembly/render kiểm tra trạng thái, scope và quyền còn hiệu lực trước khi xuất bản.
