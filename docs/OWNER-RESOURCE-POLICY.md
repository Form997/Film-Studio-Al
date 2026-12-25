# Quy chuẩn quyền tài nguyên — Owner-First Policy

**Dự án:** HAI ĐẤT AI FILM STUDIO  
**Trạng thái:** Quy chuẩn định hướng; các bước xác minh tự động đang phát triển.

## Nguyên tắc

Mọi tư liệu đưa vào sản xuất hoặc phân phối phải do người dùng/chủ sở hữu tạo ra, thuộc quyền sở hữu phù hợp, hoặc có quyền sử dụng hợp lệ. Không được coi việc tải lên là bằng chứng sở hữu.

## Quy tắc theo loại tài nguyên

- **Phông chữ:** Studio dùng font do chủ sở hữu chỉ định. Cần kiểm tra quyền cài đặt, sử dụng, nhúng vào video/tài liệu và phân phối. Tên font lưu trong giao diện không tự cung cấp file font hay xác nhận giấy phép.
- **Kịch bản, nhân vật, logo:** lưu/ghi nhận người tạo, chủ thể quyền và phạm vi quyền sử dụng. Chủ sở hữu Studio không tự động sở hữu tài nguyên do người dùng khác tải lên.
- **Hình ảnh, video, âm thanh:** ưu tiên tư liệu tự tạo hoặc có giấy phép cho đúng mục đích sử dụng, kể cả thương mại nếu dự án phân phối thương mại.
- **Model AI, dataset, plugin và asset ngoài:** kiểm tra giấy phép/điều khoản riêng từng nguồn, bao gồm điều kiện về đầu ra và phân phối.

## Các trường metadata nên có trong giai đoạn tiếp theo

- asset_id, asset_type, display_name
- creator, rights_holder
- source_uri hoặc ghi chú nguồn
- license_id, license_text_uri
- usage_scope (production, commercial, redistribution, embedding)
- proof_reference, verified_by, verified_at
- review_status (unverified, pending, approved, rejected)

## Cơ chế hiện tại trên web

Bảng Owner-First Policy trong giao diện thể hiện các quy tắc. Tên font do chủ sở hữu chỉ định hiện được lưu bền vững tại STUDIO_HOME/owner-settings.json qua API có yêu cầu STUDIO_TOKEN; giao diện tải lại thiết lập từ máy chủ và áp dụng tên font vào CSS của Studio. Tệp font phải có sẵn trên thiết bị/môi trường đang hiển thị. Hệ thống chưa có upload/cấp phát font, chưa tự kiểm tra giấy phép, và chưa nối cấu hình font với backend renderer MP4.

## Tiêu chí cho bước triển khai đầy đủ

1. Font chỉ được chọn từ font đã được chủ sở hữu cấu hình/cấp quyền.
2. Backend renderer đọc cấu hình font được xác thực; không dựa riêng vào client localStorage.
3. Font embedding/export tuân theo giấy phép.
4. Resource registry giữ nguồn, giấy phép, chủ thể quyền và audit history.
5. Tài nguyên chưa xác minh được gắn trạng thái rõ ràng và bị chặn khỏi workflow xuất bản theo chính sách.
6. Có test cho quyền thiếu, quyền bị thu hồi, font không tồn tại và file font không hợp lệ.

## Ranh giới quyền sở hữu

Chủ sở hữu ứng dụng có quyền quản trị phần mềm và chính sách; điều đó không đồng nghĩa sở hữu bản quyền mọi tài nguyên do thành viên/người dùng nhập vào.
