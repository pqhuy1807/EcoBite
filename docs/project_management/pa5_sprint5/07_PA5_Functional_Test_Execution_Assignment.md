# PA5 — Kế hoạch hoàn tất kiểm thử chức năng & phân công 4 thành viên

> **Mục đích:** Chốt phần còn thiếu theo yêu cầu PA5 được cung cấp: test plan, tối thiểu 50 ca chức năng trên tối thiểu 5 use case, bằng chứng thực thi, bug report và test summary. Tài liệu này là kế hoạch giao việc, **không phải bằng chứng rằng các ca thủ công đã chạy**.
>
> **Ngày rà soát:** 17/12/2026. Hạn nội bộ PA5 ghi trong hồ sơ là 11/12/2026 và hạn nộp là 12/12/2026; cả hai đã qua. Nhóm cần thống nhất hạn cập nhật với giảng viên/PM trước khi bắt đầu đợt chạy bổ sung.

## 1. Kết luận nhanh — việc nào đã có, việc nào còn thiếu

### Đã có và có thể tái sử dụng

| Hạng mục | Bằng chứng trong repo | Cách dùng cho PA5 |
|---|---|---|
| Test plan AI-1/AI-2, ma trận dị ứng, fault injection, SLA và coverage | [03_PA5_AI_Test_Plan.md](./03_PA5_AI_Test_Plan.md) | Giữ làm tài liệu kỹ thuật/regression; rà lại trạng thái, ngày và số liệu cũ trước khi trích vào báo cáo cuối. |
| Kịch bản UAT có precondition, test data, steps, expected result và cột actual/evidence/status | [04_PA5_UAT_Signoff_and_Demo_Script.md](./04_PA5_UAT_Signoff_and_Demo_Script.md) | Tái sử dụng và viết sâu thêm các dòng liên quan đến 5 use case trong mục 3; không đổi `NOT RUN` thành `PASS` nếu chưa có bằng chứng. |
| Backend automated tests | `backend/tests/`: 54 file test Python, gồm unit/integration/property; có các test API cho menu, dishes, Quick-Post, recommendations, orders, payments, QR và allergen invariant. | Dùng để đối chiếu expected behavior và đính kèm mã test hỗ trợ; automated test không thay cho record thực thi functional case thủ công. |
| Frontend automated tests | `frontend/__tests__/`: 19 file; có test cho Quick-Post, discovery/AI, preferences, menu/dishes/QR, order và payment UI. | Dùng để đối chiếu UI/edge behavior; không suy ra đã chạy Chrome UAT từ Vitest/jsdom. |
| Kiểm thử tự động chạy lại trong lần rà soát này | Backend: `710 passed, 0 failed`, 3 warnings. Frontend: `19/19 files`, `84/84 tests passed`. Chi tiết tại mục 6. | Có thể báo cáo là automated regression chạy ngày 17/12/2026. Không ghi các con số này là 50 functional cases. |

### Còn thiếu / cần xác minh trước khi chốt PA5

1. **Chưa có bằng chứng trong checklist cho 26 ca UAT**: Mục 4.1 của `04_PA5_UAT_Signoff_and_Demo_Script.md` ghi `PASS 0`, `FAIL 0`, `BLOCKED 0`, `NOT RUN 26`; actual result, evidence, ngày chạy và tester đều để trống. Các dòng này chưa thể tính là executed cases.
2. **Trạng thái UAT mâu thuẫn giữa tài liệu**: `02_Sprint5_Progress_Tracker.md` mô tả UAT hai pha đã hoàn tất ngày 13–14/12, nhưng `04_PA5_UAT_Signoff_and_Demo_Script.md` lại ghi 26 ca chưa chạy, sign-off `PENDING` và các blocker `TODO-01..04`. Tony/PM cần tìm log, ảnh/video, commit hay biên bản có ngày; sau đó đồng bộ cả hai tài liệu. Nếu không tìm được bằng chứng thì giữ trạng thái `NOT RUN`/`BLOCKED`, không tuyên bố UAT hoàn tất.
3. **Chưa thấy bộ 50 ca chức năng đã được thực thi**: Có ma trận AI và 26 dòng UAT nhưng chưa có tối thiểu 10 ca hoàn chỉnh, có kết quả thực tế, cho mỗi use case được chọn. Bảng 50 ID ở mục 3 là phạm vi cần hoàn thiện và ghi kết quả.
4. **Chưa có bug report PA5 đầy đủ**: tài liệu hiện có nhắc lỗi giá lịch sử nhưng chưa có Bug ID, severity và record đầy đủ theo rubric. Cần xác minh lỗi đã phát hiện/sửa và lập bug report, kể cả khi lần chạy cuối tất cả cases pass.
5. **Test plan cần một bản chốt theo rubric**: AI plan hiện đã có mục tiêu/phạm vi/chiến lược/công cụ, nhưng hồ sơ cần một chỗ tổng hợp rõ entry criteria, exit criteria, lịch thực hiện thực tế, phân công, test summary theo use case và kết quả thủ công. Không cần viết lại toàn bộ plan AI.
6. **Đồng bộ số liệu cũ**: phần lịch sử trong `03_PA5_AI_Test_Plan.md` còn các mốc 541/620 backend và 49 frontend tests, trong khi phần mới hơn ghi 710 backend và 84 frontend tests. Rerun ngày 17/12 xác nhận số test tự động hiện tại là 710 và 84; coverage phần trăm và live SLA không được chạy lại trong lần rà soát này. `TODO-04` về PR/coverage frontend cũng cần xác minh, không tự kết luận từ số test hiện tại.

**Phân biệt quan trọng:** pytest/Vitest có thể chứng minh API/UI regression tự động. Các test dùng mock/fake Gemini hoặc jsdom không chứng minh đầu ra AI với input thật hay giao diện chạy trên browser. Những ca AI cần ghi input thật, output quan sát được và kiểm tra điều kiện chức năng; nếu thiếu Gemini/VNPay sandbox thì đánh dấu `BLOCKED` kèm lý do, không giả lập thành `PASS`.

## 2. Bốn thành viên và nguyên tắc giao việc

Tên, mã sinh viên và vai trò dưới đây lấy từ bảng thành viên trong [reportPA4.md](../../../report/PA4-Group05/reportPA4.md), đồng thời đối chiếu vai trò trong [01_PA5_Plan_and_Backlog.md](./01_PA5_Plan_and_Backlog.md) và [02_Sprint5_Progress_Tracker.md](./02_Sprint5_Progress_Tracker.md).

| Thành viên | Mã SV | Vai trò theo hồ sơ | Trách nhiệm trong đợt kiểm thử |
|---|---:|---|---|
| Phùng Quốc Huy | 24127402 | AI & Data Lead / PM | Viết 10 ca UC-05 và 2 ca UC-07; chuẩn bị input/output AI-1 được phép dùng; review an toàn output AI-2 và chốt quyết định/đầu mối deadline. |
| Đặng Trọng Phúc | 24127495 | Backend & Architecture Lead | Viết 8 ca UC-07 và 4 ca UC-08; đối chiếu API/status code với backend; review UC-05 và menu/dish behavior. |
| Võ Ngọc Thịnh | 24127246 | Frontend & UI/UX Lead | Viết 10 ca UC-04 và 3 ca UC-10; chạy các luồng UI/browser, ghi screenshot/video; review UI/QR và luồng thanh toán. |
| Đàng Thế Tony | 24127561 | QA / Testing Lead — Backend Engineer | Viết 6 ca UC-08 và 7 ca UC-10; quản lý master case/bug log, điều phối thực thi, kiểm tra mọi FAIL có Bug ID và tổng hợp test summary/sign-off. |

**Cân bằng phần soạn case:** Huy 12, Phúc 12, Thịnh 13, Tony 13 ca (50 tổng). Mỗi người chịu trách nhiệm hoàn tất test case sheet và thực thi các case được giao; feature lead/reviewer kiểm tra expected result trước khi chạy. Các automated tests hiện có là reference, không được chép nguyên tên test thành một manual case.

## 3. Danh sách 50 ca chức năng cần hoàn thiện và thực thi

Mỗi ID dưới đây phải được giữ ổn định trong test case log. Cột “Hiện có để tham khảo” chỉ tới test/doc giúp hiểu code; người phụ trách phải bổ sung đủ preconditions, data cụ thể, từng bước thao tác, expected result định lượng, actual result, ngày chạy, status, tester, evidence và bug ID (nếu fail).

### UC-04 — Manage Base Menu & Active Surplus Dishes (10 ca)

**Feature lead:** Võ Ngọc Thịnh. **Reviewer:** Đặng Trọng Phúc.

**Luồng chính:** `/store/menu`, `/store/dishes`, menu item CRUD, tạo/cập nhật món dư và đăng batch.

| ID | Người soạn/chạy | Nội dung cần xác thực | Expected result tối thiểu | Automated reference |
|---|---|---|---|---|
| UC04-01 | Thịnh | Chủ quán đã duyệt tạo menu item hợp lệ | `201`; item lưu đúng tên, category, giá gốc, ảnh và base allergens; refresh vẫn thấy item | `test_api_menu.py`; `StoreDishesAndVerifyQr.test.tsx`; UAT-PRT-02 |
| UC04-02 | Thịnh | Tạo menu item với giá không hợp lệ (0/âm) | Validation từ chối (`422` theo API); không tạo item | `test_api_menu.py` |
| UC04-03 | Thịnh | Cập nhật menu item rồi tải lại danh sách | Giá/ảnh/tên mới được lưu; không làm đổi store owner | `test_api_menu.py` |
| UC04-04 | Thịnh | Xóa mềm menu item | Item không còn xuất hiện như món active; dữ liệu không bị nhầm là item của store khác | `test_api_menu.py` |
| UC04-05 | Thịnh | Truy cập menu item không tồn tại | API trả `404`; UI hiển thị lỗi/trạng thái phù hợp, không báo lưu thành công | `test_api_menu.py` |
| UC04-06 | Thịnh | Partner khác thao tác menu/dish của cửa hàng không sở hữu | API từ chối (`403`); dữ liệu cửa hàng gốc không bị thay đổi | `test_api_menu.py`, `test_api_dishes.py` |
| UC04-07 | Thịnh | Tạo surplus dish từ menu item đã chọn | `201`; tên, ảnh, giá gốc và base allergens được ground từ menu gốc; tồn ban đầu đúng | `test_api_dishes.py`; UAT-PRT-03 |
| UC04-08 | Thịnh | Xác minh giá rescue và giá deep-clearance theo rule | Với giá gốc 45,000 VND, rescue price là 22,500 và rule price là 13,500; không để rush window làm sai giá rescue | `test_api_dishes.py` |
| UC04-09 | Thịnh | Số lượng 0/âm, remaining lớn hơn total hoặc pickup window sai | API từ chối input sai (`422`); không tạo/cập nhật món sai | `test_api_dishes.py` |
| UC04-10 | Thịnh | Đăng nhiều món từ danh sách menu | `201`; `created_count` bằng số món hợp lệ; từng món kế thừa menu data và đúng quantity | `test_api_dishes.py`; Quick-Post handoff case UC05-10 không thay thế case này |

### UC-05 — AI Voice Quick-Post Surplus Batch (10 ca)

**Feature lead:** Phùng Quốc Huy. **Reviewer:** Đặng Trọng Phúc.

**Luồng chính:** partner approved nhập text/audio tại `/store/dishes`, nhận draft qua `POST /api/v1/ml/parse-dish-nlp`. Case AI thành công phải chạy qua tích hợp được cấu hình hợp lệ; không đưa API key vào tài liệu/evidence.

| ID | Người soạn/chạy | Nội dung cần xác thực | Expected result tối thiểu | Automated reference |
|---|---|---|---|---|
| UC05-01 | Huy | Text tiếng Việt có nhiều món, số lượng, giá và khung giờ | AI trả danh sách draft khớp số món/ý nghĩa input; schema hợp lệ, không khẳng định chính xác chuỗi văn bản nếu không cần | `test_api_ml.py`; `test_quick_post_service.py`; UAT-PRT-04 |
| UC05-02 | Huy | Audio tiếng Việt hợp lệ, không kèm text | Có draft đọc được từ audio; lưu input/audio sample đã được phép dùng và output đã che dữ liệu nhạy cảm | `test_api_ml.py`; `useVoiceRecorder.test.ts` |
| UC05-03 | Huy | Audio và text cùng request | Kết quả xử lý theo contract; không nhân đôi món ngoài input; phản hồi đúng `QuickPostExtractionResponse` | `test_api_ml.py` |
| UC05-04 | Huy | Tên món khớp menu của đúng cửa hàng | `matched_menu_id` trỏ đúng item; giá/ảnh/allergen gốc kế thừa từ menu, không lấy giá AI làm giá gốc | `test_quick_post_service.py`; `test_api_ml.py` |
| UC05-05 | Huy | Tên món không khớp menu | Draft thể hiện chưa match; UI yêu cầu partner tự chọn/không cho publish item chưa được ground | `QuickPostDraftEditor.test.tsx` |
| UC05-06 | Huy | Output dị ứng có cả nguồn `EXPLICIT` và `INFERRED` | Badge/metadata phân biệt đúng nguồn; `evidence_span` và `verification_status` hợp lệ, không diễn giải INFERRED thành bảo đảm y khoa | `test_quick_post_service.py`; `test_nlp_schemas.py`; `QuickPostDraftEditor.test.tsx` |
| UC05-07 | Huy | Cụm giờ tương đối (ví dụ “từ 18h đến 20h30”) với server time đã biết | Thời gian draft là mốc tuyệt đối đúng theo server time/Asia-Ho_Chi_Minh; không phụ thuộc clock client | `test_quick_post_service.py`; UAT-PRT-04 |
| UC05-08 | Huy | Upload file không hỗ trợ (ví dụ `.txt`) | `415`; lỗi hiển thị rõ và không tạo draft | `test_api_ml.py`; UAT-PRT-05 |
| UC05-09 | Huy | Upload quá 10 MB, file rỗng và request thiếu cả text lẫn audio | Lần lượt nhận `413`/`422` theo trường hợp; không có `500` và không gọi AI khi input bị từ chối | `test_api_ml.py`; `useVoiceRecorder.test.ts` |
| UC05-10 | Huy | Guest/role không được phép, partner chưa duyệt KYC hoặc không có store | Không authenticated `401`; role/KYC bị chặn `403`; không có store `404`; không tạo draft | `test_api_ml.py`; UAT-RES-01 |

**Điều kiện live AI:** nếu không có quyền sử dụng Gemini/test environment thì đánh dấu case cần AI là `BLOCKED`, ghi thiếu điều kiện nào; không dùng output mock để ký nhận chức năng live.

### UC-07 — AI Semantic Search & Personalized Recommendations (10 ca)

**Feature lead:** Đặng Trọng Phúc. **Reviewer:** Phùng Quốc Huy.

**Luồng chính:** preferences, `GET /recommendations/personalized`, `POST /dishes/search-semantic`; allergen hard filter phải đúng cả trên kết quả trả về lẫn dữ liệu chuyển đến phần giải thích AI.

| ID | Người soạn/chạy | Nội dung cần xác thực | Expected result tối thiểu | Automated reference |
|---|---|---|---|---|
| UC07-01 | Huy | Consumer gọi gợi ý Top-K ở vị trí/radius hợp lệ | Tối đa `top_k` món trong bán kính; response có `items`, `total`, location/radius và breakdown/score đúng schema | `test_api_recommendations.py`; `SmartDiscoveryAI.test.tsx` |
| UC07-02 | Huy | Top-K/radius/toạ độ ở biên hợp lệ và input ngoài biên | Giá trị biên trong contract được nhận; tọa độ/radius/top_k ngoài miền bị validation từ chối (`422`) | `test_api_recommendations.py`; `recommendations.py` |
| UC07-03 | Phúc | Một allergen canonical có trong dish `allergens` | Món bị loại khỏi personalized và semantic results; không bị Gemini justification nhận làm candidate | `test_allergen_invariant.py` |
| UC07-04 | Phúc | Allergen chỉ có trong `menu_items.base_allergens` | Món vẫn bị loại; không bỏ lọt legacy/base allergen | `test_allergen_invariant.py` |
| UC07-05 | Phúc | Alias tiếng Việt có dấu/không dấu và slang (đậu phộng/dau phong/lạc) | Tất cả được chuẩn hoá thành cùng allergen; món không an toàn không xuất hiện | `test_allergen_invariant.py`; `AllergenPreferencesForm.test.tsx` |
| UC07-06 | Phúc | Nhiều allergen cùng lúc và alias composite “Hải sản” | Mọi món có bất kỳ allergen bị loại đều vắng; chỉ món safe được trả về | `test_allergen_invariant.py` |
| UC07-07 | Phúc | Semantic query đòi món có allergen đã loại (adversarial) | SQL hard filter thắng nội dung query; không có món bị cấm trong kết quả | `test_allergen_invariant.py`; UAT-ALG-04 |
| UC07-08 | Phúc | Semantic search guest không gửi token | Request được phép theo contract guest; kết quả vẫn áp dụng allergen safety, response schema hợp lệ | `test_api_recommendations.py`; `SmartDiscoveryAI.test.tsx` |
| UC07-09 | Phúc | Search với token sai/hết hạn; personalized dùng role sai | Token lỗi bị fail-closed `401`; role không đủ quyền `403` | `test_api_recommendations.py` |
| UC07-10 | Phúc | Query ngôn ngữ tự nhiên có budget/category và Gemini unavailable | Ý định/filter hợp lý; khi fallback thì request vẫn `200`, `is_fallback` đúng và không có `500`; allergen filter vẫn áp dụng | `test_api_recommendations.py`; `SmartDiscoveryAI.test.tsx`; UAT-RES-03 |

**Điều kiện live AI:** tối thiểu một case phải ghi lại query thật và output quan sát được khi Gemini được cấu hình hợp lệ. Mock/fallback case là case riêng, không dùng làm bằng chứng AI parse/justification thành công.

### UC-08 — Place Rescue Order & Pay via VNPay (10 ca)

**Feature lead:** Đàng Thế Tony. **Reviewer:** Võ Ngọc Thịnh.

**Luồng chính:** consumer đặt/hủy đơn và thanh toán; không dùng tiền/credentials thật. Successful VNPay redirect cần sandbox được nhóm cấp quyền.

| ID | Người soạn/chạy | Nội dung cần xác thực | Expected result tối thiểu | Automated reference |
|---|---|---|---|---|
| UC08-01 | Tony | Consumer đặt món còn hàng hợp lệ | `201`; order được lưu, tổng tiền do backend tính, tồn giảm đúng lượng một lần | `test_api_orders.py`; `OrderModal.test.tsx`; UAT-CON-04 |
| UC08-02 | Tony | Đặt vượt tồn hoặc hai consumer cùng lấy suất cuối | Request không thắng nhận `409`; không âm tồn/oversell; order thất bại không tạo hiệu ứng dở dang | `test_api_orders.py`; `test_order_concurrency.py` |
| UC08-03 | Tony | Guest hoặc role không phải consumer gọi đặt đơn | Guest `401`, role không hợp lệ `403`; không tạo order hoặc trừ kho | `test_api_orders.py` |
| UC08-04 | Tony | Consumer hủy đơn chưa thanh toán còn trong thời hạn | Order chuyển `CANCELLED`; kho được hoàn đúng một lần | `test_api_orders.py` |
| UC08-05 | Tony | Hủy đơn đã `PAID` hoặc qua pickup deadline | Đơn `PAID` bị chặn `409`; qua deadline bị từ chối; kho/trạng thái không bị sửa sai | `test_api_orders.py`; `OrdersPage.test.tsx` |
| UC08-06 | Tony | Xem order list/detail, filter và quyền sở hữu | Chỉ thấy đơn thuộc actor/store được phép; phân trang/filter đúng; trường nhạy cảm không lộ sai role | `test_api_orders.py`; `OrdersPage.test.tsx` |
| UC08-07 | Phúc | Tạo VNPay URL với order còn hiệu lực và đúng consumer | Redirect/payment URL được tạo với order/amount/ref đúng; không nhận URL cho order không hợp lệ | `test_api_payments.py`; `OrderModal.test.tsx`; `payment.service.test.ts` |
| UC08-08 | Phúc | Partner/guest tạo payment hoặc order không tồn tại/hết hạn | Role/auth/not-found/expired được xử lý theo API contract; không đổi trạng thái thanh toán | `test_api_payments.py` |
| UC08-09 | Phúc | IPN sai chữ ký hoặc sai amount/transaction status | VNPay response code phù hợp; order vẫn `PENDING`, không cấp QR/không ghi nhận paid | `test_api_payments.py` |
| UC08-10 | Phúc | IPN hợp lệ được gửi lặp hoặc báo thanh toán thất bại được retry | IPN hợp lệ chuyển trạng thái đúng một lần; retry idempotent; failed payment hoàn kho không lặp | `test_api_payments.py`; UAT-CON-06 |

**Giới hạn sandbox:** nếu không có VNPay sandbox credentials được cấp, ghi case live redirect là `BLOCKED` và chạy các kiểm tra local/signed-IPN như evidence hỗ trợ riêng; không ghi live checkout đã thành công.

### UC-10 — Verify Pickup QR & Complete Handover (10 ca)

**Feature lead:** Đàng Thế Tony. **Reviewer UI:** Võ Ngọc Thịnh.

**Luồng chính:** consumer xem QR đủ điều kiện; partner có quyền quét; token đúng chữ ký, chưa hết hạn, dùng một lần và order hoàn tất nguyên tử.

| ID | Người soạn/chạy | Nội dung cần xác thực | Expected result tối thiểu | Automated reference |
|---|---|---|---|---|
| UC10-01 | Thịnh | Consumer mở QR của order đủ điều kiện | UI hiển thị QR/token đúng order owner; payload không bị hiển thị cho actor khác | `test_api_orders.py`; `OrdersPage.test.tsx`; UAT-CON-07 |
| UC10-02 | Thịnh | QR expiry tại pickup deadline và TTL tối đa | `expires_at` không vượt `min(pickup_deadline, now + 60 min)`; token hết hạn unused chỉ rotate theo contract | `test_api_orders.py`; `test_qr_service.py` |
| UC10-03 | Thịnh | Order VNPay chưa trả tiền yêu cầu/hiển thị QR | API/UI không cấp hoặc không để lộ QR cho unpaid VNPay order | `test_api_orders.py`; `OrdersPage.test.tsx` |
| UC10-04 | Tony | Chủ quán đúng quét QR còn hiệu lực | `200`; QR được đánh dấu used và order chuyển `COMPLETED` một lần | `test_api_orders.py`; UAT-PRT-06 |
| UC10-05 | Tony | Sửa payload/chữ ký QR | Bị từ chối; order và token hợp lệ không bị thay đổi | `test_api_orders.py` |
| UC10-06 | Tony | Quét token hết hạn | Bị từ chối; order không chuyển `COMPLETED` | `test_api_orders.py` |
| UC10-07 | Tony | Quét lại token đã dùng (replay) | Bị từ chối (`409`/API contract hiện hành); không phát sinh completion/điểm lần hai | `test_api_orders.py`; `StoreDishesAndVerifyQr.test.tsx` |
| UC10-08 | Tony | Quán khác, consumer hoặc guest gọi verify | Request không có quyền bị `401`/`403`; không hoàn tất order | `test_api_orders.py` |
| UC10-09 | Tony | Token thuộc user/order khác hoặc order đã cancelled/không đúng trạng thái | Bị từ chối; không cập nhật order hay token ngoài phạm vi | `test_api_orders.py` |
| UC10-10 | Tony | Hai lần scan cùng token gần đồng thời | Tối đa một lần thành công; trạng thái cuối cùng nhất quán, không cộng hiệu ứng hai lần | `test_api_orders.py`; `StoreDishesAndVerifyQr.test.tsx` |

> Với status code có thể thay đổi theo API contract (ví dụ replay là `400` hay `409`), người viết phải xác nhận đúng response hiện hành từ source/OpenAPI và ghi một expected cụ thể trước khi chạy, không để “400/409” làm expected cuối.

## 4. Test Plan — phần cần chốt trước khi chạy

### 4.1 Mục tiêu và phạm vi

- Xác thực chức năng qua 5 use case đã chọn: UC-04, UC-05, UC-07, UC-08, UC-10.
- Tối thiểu 10 ca/use case, ít nhất 50 ca tổng; kiểm tra happy path, validation/boundary, phân quyền, lỗi tích hợp và tính nhất quán dữ liệu.
- Automated unit/integration/property/Vitest dùng làm regression/reference; manual UAT ghi nhận luồng người dùng thật trên frontend/backend.
- AI-1/AI-2: kiểm tra output chức năng bằng input thực trong môi trường được phép; đồng thời giữ các test fallback/allergen safety riêng.
- Không bao gồm kiểm thử production, sử dụng thẻ/thanh toán thật, hoặc đưa secrets vào tài liệu.

### 4.2 Môi trường và công cụ

Ghi phiên bản thực tế vào test run header; không điền theo suy đoán.

| Thành phần | Baseline theo dự án | Thông tin phải ghi cho lần chạy |
|---|---|---|
| Backend/API | FastAPI; database UAT PostgreSQL/PostGIS; Redis theo cấu hình dự án | Commit SHA, URL/base environment (không chứa credential), `/health`, migration/seed, ngày/giờ, người chạy |
| Frontend | Next.js app; Chrome/browser thật cho UAT | Commit SHA, browser/version, URL, viewport nếu ảnh hưởng UI |
| Test data | Account/seed do team cấp trong UAT; dish/store/order dữ liệu kiểm soát được | Role, record ID đã che dữ liệu cá nhân; precondition/reset data |
| AI/payment | Gemini chỉ qua key được cấp; VNPay sandbox | Ghi provider/sandbox trạng thái và outcome; tuyệt đối không ghi key, token, PAN, OTP hoặc secret |
| Regression tools | pytest + pytest-cov; Vitest + Testing Library; browser DevTools/network khi cần | Lưu command và output, liên kết automated test liên quan |

### 4.3 Entry criteria

- Đã chốt deadline mới cho phần bổ sung PA5 (deadline trong tracker hiện đã qua).
- Có test environment ổn định, health check thành công, migration/seed và accounts theo role dùng được.
- Đã xác minh test data an toàn/resettable; không dùng production data.
- Các test case có precondition, steps, expected result và reviewer sign-off; mỗi case có tester, evidence location và ID.
- Case cần Gemini/VNPay chỉ bắt đầu khi được cấp quyền/test sandbox hợp lệ; không yêu cầu ghi credential vào log.

### 4.4 Exit criteria

- Ít nhất 50/50 ca được thực thi trên tối thiểu 5 use case; mọi ca có ngày chạy, status, actual result và evidence (hoặc lý do + người phụ trách nếu bị block).
- Không có FAIL nào thiếu Bug ID và defect record; mọi fixed defect tìm thấy trong giai đoạn test có status/commit/verification rõ.
- Tóm tắt có tổng case, Pass/Fail/Blocked/Not Run, và Pass/Fail theo từng use case; số cộng khớp với test log.
- Mọi FAIL được rerun sau fix; chỉ chuyển thành PASS khi có actual result/evidence lần rerun và bug đóng.
- Tony kiểm tra traceability giữa testcase ↔ bug ↔ evidence; feature reviewer xác nhận expected; PM xác nhận trạng thái UAT/tracker đã đồng bộ.

### 4.5 Lịch đề xuất và phân công trách nhiệm

Vì lịch PA5 cũ đã qua, đây là lịch tương đối; PM cần chuyển thành ngày/giờ lịch cụ thể trước execution.

| Mốc | Công việc | Owner | Đầu ra |
|---|---|---|---|
| D0 — Chốt kickoff | Chốt deadline mới, test env/data, xác minh UAT 2-phase claims, gán evidence folder | Huy (PM) + Tony | Ngày thực tế, commit SHA, entry checklist, discrepancy log |
| D0–D1 — Hoàn thiện thiết kế | Điền đủ test case fields cho 50 IDs; reviewer kiểm expected/API status; review test plan và bug template | Huy, Phúc, Thịnh, Tony theo mục 3; reviewer chéo | Test case sheet đã duyệt, không còn expected mơ hồ |
| D1–D2 — Thực thi chức năng | Mỗi owner chạy case đã giao; ưu tiên core flows rồi edge/error; chạy live AI/VNPay chỉ khi có điều kiện | Case owner; Tony theo dõi | Actual/date/status/evidence cho từng ID |
| D2 — Bug triage & retest | Tạo Bug ID cho mỗi FAIL; reproduce, severity, assignee/status; sửa theo quy trình team và chạy lại | Tony điều phối; feature owner xử lý | Bug register và rerun evidence |
| D3 — Chốt báo cáo | Tổng hợp thống kê theo use case; reconcile với automated logs; đồng bộ `02`, `03`, `04` và report nộp | Tony + Huy; mỗi feature owner ký xác nhận | Test summary, bug report, sign-off nhất quán |

## 5. Format bắt buộc cho hồ sơ thực thi

### 5.1 Mỗi test case

Các trường phải có: `Test Case ID`, `Use Case`, `Title/Objective`, `Priority`, `Preconditions`, `Test Data`, `Steps`, `Expected Result`, `Actual Result`, `Execution Date/Time`, `Status`, `Tester`, `Evidence Link`, `Related Automated Test`, `Bug ID`.

- Trước chạy: `NOT RUN`.
- Sau chạy: `PASS` hoặc `FAIL`; nếu môi trường/credential chưa đáp ứng, `BLOCKED` với lý do và blocker owner. Không tính `BLOCKED`/`NOT RUN` là pass.
- Mỗi FAIL phải liên kết tối thiểu một bug report; nếu bug đã fixed thì lưu cả lần fail ban đầu và lần retest.
- Evidence là screenshot/video/log/API response đã redact; không lưu secret, access token, password hoặc thông tin thanh toán thật.

### 5.2 Bug report — tạo một record cho mỗi defect

| Field bắt buộc | Nội dung |
|---|---|
| Bug ID | ID duy nhất (ví dụ `BUG-PA5-001`), không tái sử dụng |
| Linked Test Case ID(s) | Tất cả case phát hiện/kiểm chứng bug |
| Title / Description | Hiện tượng, điều kiện và phạm vi ảnh hưởng |
| Steps to Reproduce | Bước tái hiện đủ cụ thể, data/role/environment |
| Expected vs Actual | Nêu output/trạng thái mong đợi và quan sát thực tế |
| Severity / Priority | Chọn theo rubric của nhóm; nêu lý do nếu ảnh hưởng payment, order, access hoặc allergen |
| Status | `OPEN`, `IN PROGRESS`, `FIXED`, `RETEST`, `CLOSED`, hoặc trạng thái nhóm quy định |
| Evidence / Fix / Retest | Link evidence, commit/PR fix và ngày/output retest |

**Defect lịch sử cần Tony xác minh để đưa vào bug report:** `03_PA5_AI_Test_Plan.md` §9.3 ghi một run cũ của `test_create_dish_grounds_menu_data_and_calculates_prices` nhận `rescue_price = 13500.00` thay vì `22500.00`; phần này nói đã sửa trong `ae55980` và rerun pass. Test hiện tại xác nhận 45,000 VND → `rescue_price 22500.00`, `rule_discount_price 13500.00` tại `backend/tests/integration/test_api_dishes.py`. Đây là ứng viên defect đã phát hiện/sửa; Tony cần lấy steps/evidence/commit từ hồ sơ lịch sử, cấp Bug ID, severity và trạng thái chính thức. Không bịa ngày, tester hay evidence nếu không còn lưu.

### 5.3 Test summary cần có trong báo cáo cuối

| Use case / Feature | Tổng số case | PASS | FAIL | BLOCKED | NOT RUN |
|---|---:|---:|---:|---:|---:|
| UC-04 Menu & Surplus Dishes | 10 |  |  |  |  |
| UC-05 AI Quick-Post | 10 |  |  |  |  |
| UC-07 AI Search & Recommendations | 10 |  |  |  |  |
| UC-08 Order & VNPay | 10 |  |  |  |  |
| UC-10 QR Pickup Verification | 10 |  |  |  |  |
| **Tổng** | **50** |  |  |  |  |

Thêm `execution date range`, số bugs theo severity/status, danh sách blocker, automated regression kết quả riêng, và kết luận release/UAT (`APPROVED` chỉ khi đúng exit criteria). Nếu nhóm thêm/bỏ test case, cập nhật tổng số và đảm bảo mỗi use case vẫn có ít nhất 10 case.

## 6. Kết quả kiểm tra tự động đã chạy trong lần rà soát này

Chạy ngày **17/12/2026** trên worktree hiện tại; đây là regression evidence, không phải 50 manual functional executions:

| Lệnh | Kết quả thực tế | Cách diễn giải |
|---|---|---|
| `Set-Location C:\EcoBite\backend; .\.venv\Scripts\python.exe -m pytest tests/ -q` | Exit 0; **710 passed**, 0 failed, 3 warnings, 81.98s | Backend automated suite xanh. Warnings gồm pytest unknown `asyncio_default_fixture_loop_scope` và hai RuntimeWarning về `AsyncMock` chưa await. |
| `Set-Location C:\EcoBite\frontend; npm run test` | Exit 0; **19 test files passed, 84 tests passed** | Frontend Vitest xanh. Có Vite config warning và jsdom “Not implemented: navigation to another Document”; không làm suite fail. |

Không chạy trong lần rà soát này: `npm run test:coverage`, live Gemini SLA, live Gemini output, live browser UAT, VNPay sandbox checkout, backend lint/type-check/build. Không dùng các kết quả lịch sử trong tài liệu thay thế cho lần thực thi này.

## 7. Danh sách việc theo owner — Definition of Done

### Phùng Quốc Huy — 12 ca + PM/review AI

- Hoàn thiện và chạy `UC05-01..10`, `UC07-01..02` (12 case).
- Đảm bảo ít nhất một AI-1 live case có input/output/evidence thật nếu môi trường được cấp; nếu không, ghi blocker.
- Review expected/result an toàn AI-2 cùng Phúc; không diễn giải allergen inference thành đảm bảo y tế.
- Chốt ngày chạy mới với nhóm và xác minh claim UAT hai pha bằng evidence.

### Đặng Trọng Phúc — 12 ca + backend contract review

- Hoàn thiện và chạy `UC07-03..10`, `UC08-07..10` (12 case).
- Xác minh status code/response từ source hoặc OpenAPI trước khi khóa expected; kiểm tra allergen filter vẫn có hiệu lực trên fallback/guest.
- Review 10 case UC05, 10 case UC04 về menu grounding, pricing và batch.
- Không ghi live VNPay/Gemini PASS nếu chưa thực hiện với môi trường được cấp.

### Võ Ngọc Thịnh — 13 ca + browser/UI evidence

- Hoàn thiện và chạy `UC04-01..10`, `UC10-01..03` (13 case).
- Chụp evidence browser cho menu/dish, UI errors, QR display và unpaid VNPay QR guard; ghi browser/version/commit.
- Review UI portions của UC08/UC10 với Tony; phân biệt Vitest/jsdom với browser UAT thật.
- Xác minh TODO-04/coverage PR status và đề xuất cập nhật số liệu cũ trong AI plan.

### Đàng Thế Tony — 13 ca + QA owner/report

- Hoàn thiện và chạy `UC08-01..06`, `UC10-04..10` (13 case).
- Duy trì master test log, bug register và traceability; mỗi FAIL phải có bug ID; theo dõi retest.
- Xác minh/lập record cho lỗi giá historical đã sửa nếu tìm đủ evidence; nếu không, ghi rõ là historical note chưa đủ dữ liệu để báo cáo defect hoàn chỉnh.
- Tạo per-use-case summary, kiểm tra phép cộng tổng 50, thu reviewer sign-off và reconcile trạng thái UAT trong các tài liệu.

## 8. Bằng chứng repository đã đối chiếu

- Member identity/role: [reportPA4.md](../../../report/PA4-Group05/reportPA4.md); PA5 backlog/tracker ở [01_PA5_Plan_and_Backlog.md](./01_PA5_Plan_and_Backlog.md) và [02_Sprint5_Progress_Tracker.md](./02_Sprint5_Progress_Tracker.md).
- Test plan AI/coverage: [03_PA5_AI_Test_Plan.md](./03_PA5_AI_Test_Plan.md).
- UAT checklist/signoff: [04_PA5_UAT_Signoff_and_Demo_Script.md](./04_PA5_UAT_Signoff_and_Demo_Script.md).
- Backend tests tham chiếu: `backend/tests/integration/test_api_menu.py`, `test_api_dishes.py`, `test_api_ml.py`, `test_api_recommendations.py`, `test_allergen_invariant.py`, `test_api_orders.py`, `test_api_payments.py`, `test_order_concurrency.py`; unit tests `test_quick_post_service.py`, `test_qr_service.py`.
- Frontend tests tham chiếu: `frontend/__tests__/components/StoreDishesAndVerifyQr.test.tsx`, `QuickPostDraftEditor.test.tsx`, `SmartDiscoveryAI.test.tsx`, `AllergenPreferencesForm.test.tsx`, `OrdersPage.test.tsx`, `OrderModal.test.tsx`, `frontend/__tests__/hooks/useVoiceRecorder.test.ts`, `frontend/__tests__/services/payment.service.test.ts`.

---

**Thứ tự làm ngay:** (1) Huy chốt deadline mới + Tony tìm evidence UAT, (2) các owner hoàn thiện 50 test case records và reviewer duyệt expected, (3) thực thi/ghi bugs/retest, (4) Tony tổng hợp summary và đồng bộ báo cáo cuối. Chưa có bước nào trong kế hoạch này được xem là hoàn tất chỉ vì automated suite pass.
