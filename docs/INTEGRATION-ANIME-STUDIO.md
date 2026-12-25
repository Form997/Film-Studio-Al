# Tích hợp ý tưởng Anime Studio vào HAI ĐẤT AI FILM STUDIO

## Mục tiêu

Lấy cách tổ chức quy trình sản xuất anime theo các bộ phận, kiểm tra khả năng máy, chọn công cụ theo từng cảnh và yêu cầu người dùng duyệt ở các mốc quan trọng làm cảm hứng để cải tiến Film-Studio-Al. Đây là tích hợp theo hướng kiến trúc; không thay thế lõi FastAPI, project JSON, VideoEngine contract, ComfyUI adapter hay FFmpeg.

## Nguồn tham khảo

- Repository: https://github.com/seeconever/anime-studio
- Tệp skill tham khảo: `skills/anime-studio/SKILL.md`
- Giấy phép kho nguồn: MIT (xem LICENSE của repository nguồn).
- Kiểm tra nội dung và giấy phép: 2026-12-25.

Các nguyên tắc áp dụng:
1. Chẩn đoán môi trường trước khi đề nghị workflow/model.
2. Chọn một số adapter/bộ phận vừa đủ cho cảnh, không gọi tất cả công cụ.
3. Phân đoạn pipeline: kịch bản, cast, storyboard, keyframe, màu, motion, cleanup/QA, audio, assembly, final QA.
4. Đặt điểm duyệt của con người trước các bước tốn tài nguyên hoặc khó đảo ngược.
5. Kiểm tra frame/media thực tế; trạng thái gửi tác vụ không phải bằng chứng render hoàn tất.
6. Truy xuất nguồn gốc đầu ra: dữ liệu do người dùng cung cấp, code-render, model và workflow cần phân biệt rõ.

## Phần triển khai ban đầu

`studio/production_workflow.py` tạo kế hoạch quy trình xác định (deterministic) từ trạng thái project hiện có. Endpoint preview chỉ mô tả công đoạn, đầu vào thiếu và checkpoint; nó không thực thi model, không đánh dấu người dùng đã duyệt và không khẳng định media được sinh ra.

## Giới hạn và các giai đoạn sau

- Preview hiện chỉ đọc project JSON và artifact metadata; chưa ghi trạng thái review.
- Chưa có capability probe cho GPU/RAM/VRAM/model, chưa có router tự động chọn adapter.
- Chưa có UI riêng để duyệt checkpoint, xem frame/contact sheet hoặc QA audio/video.
- Chưa nối voice/music/lip-sync adapter vào pipeline.
- Mọi tích hợp model phải giữ opt-in, bảo vệ token, ghi model/version, và test adapter riêng.
- Không sao chép ảnh, clip demo, model weights, hay tài sản của bên thứ ba từ repo tham khảo.

## Nghiệm thu

- Unit tests cho project rỗng, điều kiện prerequisite, plan hash ổn định và shape sai.
- CI phải chạy test mới cùng toàn bộ pytest suite.
- Đầu ra API dùng nhãn `plan_only` và `not_executed` để tránh báo sai trạng thái.
