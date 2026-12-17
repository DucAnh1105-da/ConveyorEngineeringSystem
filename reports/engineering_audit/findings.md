# Danh sách lỗi Audit CES 1.1.0

Báo cáo chính: `CES_ENGINEERING_UPGRADE_REPORT.md`. File này ghi nhanh ID/mức/vị trí/trạng thái/nguyên nhân/evidence.

| ID | Mức | Vị trí | Vấn đề | Trạng thái 1.1.0 | Evidence / test |
|---|---|---|---|---|---|
| F-01 | HIGH | `drivetrain/motor.py::select_motor` | Dòng điện áp dụng `eta_motor` lần hai: `I=P_in/(sqrt3*U*eta*PF)` khi `P_in` đã là điện đầu vào | Đã sửa | 1000 W, 0.60 kW custom, eta 0.80, PF 0.85, 400 V: 2.122611 A; cũ 2.653264 A. `test_motor_current_does_not_reapply_efficiency` |
| F-02 | HIGH | `conveyor/resistance.py`, `engine.py` | Khởi động chỉ `m_G*v²`; không có m_eq toàn dây, J_mass/J_drive/J_motor_eq; T_acc dùng `F_A*v/omega` | Đã sửa bằng `conveyor/startup.py` + section `startup_dynamics`; inertias tuỳ chọn | Benchmark 10 m/10+20 kg/m/R=0.5/Jp=0.5/i=10/1450/t=1: F=302 N, T=114.642 N.m. `test_startup_known_mass_and_inertia`; `test_engine_uses_startup_values_consistently` |
| F-03 | HIGH | `drivetrain/power_flow.py`, `engine.py` | Imbalance so sánh `T_gearbox_out` với `T_pulley_req`, bỏ qua `eta_coupling`; không tách output coupling | Đã sửa: `T_coupling_out=T_gb*eta_c`, imbalance theo coupling output; thêm node/quantity | Matched ratio 15.12/95 rpm/R=0.2/F=500/eta 0.98: imbalance <0.5 N.m; P=Tω mọi node. `test_power_flow_power_torque_consistency`; engine default -0.171 N.m do ratio 15.12 vs target 15.184 |
| F-04 | MEDIUM | `mechanical/pulley.py`, `engine.py` | Khối lượng hình trụ đặc; radial `T1+T2` đại số (sai khi wrap <180°) | Đã sửa: shell/2 end discs/hub/lagging, inertia components, vector cosin | 120°: 2890 N vs sum 3287 N; mass tổng 21.570 kg < đặc ~83.3 kg. `test_pulley_vector_load_and_mass_components` |
| F-05 | MEDIUM | `engine.py::gear_design` | Thiếu quantity đường kính vòng chia/lực radial/axial | Đã bổ sung quantity | CLI/PDF `Stage N pinion/gear pitch diameter`, `radial/axial force`; không đổi kết quả bền/tiếp xúc |
| F-06 | MEDIUM | `mechanical/bearing.py`, `engine.py` | Chỉ basic ISO 281 L10; không có modified life/load spectrum/reliability | Giới hạn/warning; chưa mô hình hóa | Warning "Basic ISO 281 L10..."; benchmark L10 3600 h |
| F-07 | MEDIUM | `mechanical/frame.py`, `engine.py` | Chỉ UDL simply supported; không có point/drive load/buckling | Giới hạn/warning; chưa mô hình hóa | Warning "UDL beam only..."; benchmark frame cũ |
| F-08 | MEDIUM | `mechanical/shaft.py` | Uốn 1 mặt phẳng, torsion constant, bending nominal; chưa bimoment 2 mặt phẳng/shoulder/keyway chi tiết | Giới hạn; chưa mở rộng full bimoment | Benchmark shaft M=249.875 vs 250 (rel 5.0e-4), stress khớp; keyway chỉ torsion |
| F-09 | LOW | `engine.py`, `reporting/pdf_report.py` | Công thức hiển thị dòng điện còn `...*eta*PF`; limitations chưa nêu model mới | Đã sửa | PDF hiển thị `I=P_in*1000/(sqrt(3)*V*PF)` / 1 pha; mục Model limitations |
| F-10 | LOW | `pyproject.toml`, `README.md`, `REPORT.md`, `results.py`, `pdf_report.py` | Version/README/REPORT còn 1.0.0/76 test/11 trang/17 section | Đã cập nhật | 1.1.0; 88 passed; 13 trang; 18 section |
| F-11 | LOW | `conveyor/resistance.py` | Hàm standalone giữ công thức khởi động rút gọn; engine dùng model động | Giữ tương thích API; tài liệu rõ | `calculate_resistance` standalone; engine `startup.calculate_startup` |
| F-12 | MEDIUM | `drivetrain/motor.py`, `engine.py` | Giả định 3 pha 400 V; không tôn trọng loại nguồn/điện áp | Đã thêm `supply_phases`/`supply_voltage_v`; mặc định 3 pha 400 V | Test engine 230 V/1 pha; test 3 pha 400 V |

**Không còn CRITICAL mở.** HIGH F-01/F-02/F-03 và MEDIUM F-12 đã sửa; F-04–F-08 là hạn chế mô hình MEDIUM, không phải lỗi công thức đã biết. F-05–F-11 là bổ sung/tài liệu/low-risk.

**Đã commit/push** implementation `9463222` lên `DucAnh1105-da/ConveyorEngineeringSystem` (master); cập nhật tài liệu trong commit tiếp theo.