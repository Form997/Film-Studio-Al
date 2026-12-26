# Asset Registry — sổ đăng bộ tư liệu

## Mục đích và ranh giới
Registry lưu metadata về nguồn, người tạo, chủ thể quyền, giấy phép, phạm vi sử dụng và lịch sử xét duyệt. **Việc đăng ký hoặc kiểm tra metadata không tự chứng minh bản quyền, tính hợp lệ của giấy phép, hay chất lượng nội dung.** Chủ Studio cần đối chiếu chứng từ/điều khoản nguồn trước khi phê duyệt.

## Schema 1.0
- `asset_id`: UUID; `asset_type`: font/script/character/logo/image/video/audio/ai_model/dataset/plugin/other.
- `creator`, `rights_holder`, `source_uri`, `license_id`, `license_text_uri`, `allowed_scopes`, `proof_reference`, `notes`.
- `review_status`: unverified → pending / approved / rejected / revoked.
- `verified_by`, `verified_at`, timestamps.
- `audit_log`: event UUID, timestamp, actor, event, asset ID, transition details.

## Gắn tài nguyên vào cảnh
- Trường `asset_ids` nằm trực tiếp trong mỗi scene object.
- `POST /api/projects/{project_id}/scenes` chấp nhận asset_ids khi tạo scene.
- `PUT /api/projects/{project_id}/scenes/{scene_id}/assets` thay danh sách asset IDs gắn với một cảnh. Tất cả ID phải có trong registry, nhưng chưa cần approved lúc gắn.
- Một cảnh không có asset IDs sẽ bị chặn khi xuất MP4.

## API
- `GET /api/assets` — danh sách metadata.
- `GET /api/assets/audit` — lịch sử sự kiện.
- `POST /api/assets` — đăng ký mới, bắt đầu ở trạng thái unverified.
- `PUT /api/assets/{asset_id}/review` — chủ Studio cập nhật xét duyệt.
- POST/PUT yêu cầu `STUDIO_TOKEN` cấu hình và gửi header `X-Studio-Token`.

## Rights Gate trước/sau xuất MP4
- Cả endpoint render MP4 và assembly MP4 lẫn hàm assembly độc lập đều gọi `authorize_project_export`.
- Từng scene phải có asset IDs; mọi ID phải đăng ký, trạng thái chính xác là `approved`, và `allowed_scopes` chứa `production` (quyền cho quá trình sản xuất/render nội bộ).
- MP4 đã xuất cũng bị chặn tải xuống nếu quyền hiện hành không còn thỏa mãn (ví dụ asset bị revoked).
- Mỗi lần xét cổng quyền được ghi audit event `export_authorized` hoặc `export_blocked` cùng issue details.
- Từ chối fail-closed; endpoint trả lỗi thay vì tạo/tải MP4 khi không đạt điều kiện.
- **Chưa có cổng riêng xác minh scope `commercial`/`redistribution` khi phát hành hoặc phân phối phim**; đây là giai đoạn cần được kiểm tra riêng, không suy ra từ quyền production.

Registry lưu tại `STUDIO_HOME/assets-registry.json`, ghi file nguyên tử (temp file + replace), phù hợp ứng dụng local-first một người dùng; chưa có cơ chế khóa đa tiến trình hoặc chia sẻ multi-user.

## Giới hạn
Cổng này là policy check dựa trên hồ sơ mà chủ Studio nhập và xét duyệt thủ công. Nó **không** tự xác minh quyền pháp lý, giấy phép, URL, chứng từ hay claims của người đăng ký. Không phải tư vấn pháp lý. Chưa được thiết kế cho SaaS/multi-user.
