# Báo cáo Audit, Refactor & Nâng cấp Conveyor Engineering System (CES)

**Phiên bản:** CES 1.1.0  
**Ngày:** 2026-12-17  
**Môi trường:** Windows 11, Python 3.14.9, venv `.venv`, MiKTeX không cần cho báo cáo này  
**Phạm vi:** Audit/refactor/upgrade repository `ConveyorEngineeringSystem`; engine tính toán, GUI, CLI, báo cáo PDF/Excel, tối ưu và kiểm chứng.  
**Trạng thái:** Đã xử lý các lỗi HIGH; còn giới hạn MEDIUM được ghi rõ. Đã commit/push implementation `9463222` lên `DucAnh1105-da/ConveyorEngineeringSystem` (master); báo cáo này được cập nhật trong commit tài liệu tiếp theo. Chưa có validation thực nghiệm/FEA, chưa có chứng nhận thiết bị.

> Báo cáo này viết bằng tiếng Việt, thuật ngữ kỹ thuật tiếng Anh đặt trong ngoặc khi cần. Các con số lấy từ chạy thực tế trên repository hiện tại; không có số liệu được tạo giả.

---

## A. Executive Summary

### A.1 Trạng thái trước và sau nâng cấp

| Hạng mục | Trước (1.0.0) | Sau (1.1.0) |
|---|---|---|
| Test suite | 76 passed | **88 passed, 0 failed** (~10.6 s) |
| Section tính toán | 17 | **18** (thêm `startup_dynamics`) |
| PDF mẫu | 11 trang | **13 trang** (cơ cấu mới, hạn chế mô hình) |
| Excel mẫu | 10 sheet | **10 sheet** (giữ nguyên, bổ sung quantity mới) |
| Cảnh báo mặc định | 1 (keyway) | **4** (quán tính start-up chưa đủ, keyway, bearing basic L10, frame UDL) |
| Khởi động | Chỉ dùng lực cản dạng `m_G*v²`, không có quán tính quay | Có `startup_dynamics` với m_eq, J_mass, J_drive, J_motor_eq, T_acc, F_A; quán tính động cơ/hộp/coupling là dữ liệu tuỳ chọn |
| Tang | Khối lượng hình trụ đặc, radial `T1+T2` | Shell/end discs/hub/lagging tách riêng, inertia từng thành phần, radial là tổng vector |
| Dòng điện | Công thức áp dụng hiệu suất hai lần | `P_e = P_shaft/eta_m`; `I = P_e*1000/(sqrt(3)*U*PF)` (3 pha) hoặc `I = P_e*1000/(U*PF)` (1 pha) |
| Power flow | So sánh mô-men đầu ra hộp giảm tốc với mô-men tang | So sánh mô-men ra coupling `T_gb*eta_coupling` với mô-men tang; có node coupling output |
| Chọn nguồn | Giả định 3 pha 400 V | Hỗ trợ 1 pha/3 pha và `supply_voltage_v`; mặc định 3 pha 400 V |

### A.2 Các vấn đề quan trọng đã xử lý

1. **Dòng điện động cơ (HIGH):** bỏ hiệu suất động cơ bị áp dụng lần hai trong công thức dòng điện; thêm 1 pha/3 pha và điện áp đầu vào.
2. **Động lực khởi động (HIGH):** thay mô hình gia tốc rút gọn bằng mô hình khối lượng tương đương/quán tính phản ánh; bổ sung section `startup_dynamics`.
3. **Cân bằng công suất/mô-men (HIGH):** power flow giờ kiểm tra mô-men tại output coupling, không phải output hộp giảm tốc; mỗi cấp hiệu suất chỉ áp dụng một lần.
4. **Tang (MEDIUM):** thay giả định hình trụ đặc bằng shell + 2 end discs + hub + lagging; radial load theo luật cosin.
5. **Bánh răng (MEDIUM):** bổ sung mô-men/đường kính vòng chia, lực radial/axial cho từng tầng.
6. **Báo cáo/tài liệu (LOW):** sửa công thức hiển thị dòng điện, nâng version, cập nhật README/REPORT và bổ sung benchmark độc lập.

### A.3 Đánh giá tổng quan

CES 1.1.0 là công cụ **sàng lọc/nghiên cứu kỹ thuật** chạy ổn định, có engine tách khỏi GUI, CLI xuất báo cáo và bộ test 88 case pass. Các lỗi HIGH đã sửa và có benchmark độc lập. Các mô hình còn lại (shaft 1D, bearing basic L10, frame UDL, gear Lewis/Hertz) là **preliminary**, không thay thế FEA, kiểm định nhà sản xuất hay site-specific review. Không tuyên bố hoàn toàn cho các mục chưa kiểm chứng bằng dữ liệu thực nghiệm.

---

## B. Repository Audit

### B.1 Cấu trúc ban đầu (tóm tắt)

```text
ConveyorEngineeringSystem/
  pyproject.toml, README.md, REPORT.md, LICENSE, .gitignore
  src/conveyor_engineering/
    core/        units, constants, materials, validation, data_models, results
    specification/ project persistence/history, conveyor input helpers
    conveyor/    geometry, capacity, resistance, belt_tension, belt_selection
    drivetrain/  motor, gearbox, gear, coupling, power_flow
    mechanical/  shaft, bearing, pulley, roller, frame
    verification/ strength, fatigue, deflection, safety_factor
    integrations/ mecheng, gmsh, ansys, solidworks adapters
    optimization/ sizing, design_search
    reporting/   pdf_report, excel_report, bom, charts
    ui/          main_window, main
    engine.py, cli.py, __init__.py
  tests/{unit,integration,validation}/
  examples/horizontal_conveyor/example.py
  data/{README,materials,motors,bearings,gearboxes}/...
  outputs/ (example reports; gitignored)
```

### B.2 Các module/luồng đã kiểm tra

- **Core/data:** Pydantic models, đơn vị SI, validation, result models; luồng `SystemInput -> analyze_system -> SectionResult/QuantityResult`.
- **Conveyor:** geometry/capacity, resistance, belt tension, belt selection; công thức ba ổ lăn, Q = 3600*A*v*rho*fill/1000, Euler T1/T2.
- **Drivetrain:** motor selection, 2-stage gearbox/gear pair, coupling, power flow; chuỗi motor -> coupling -> gearbox -> pulley -> conveyor.
- **Mechanical:** shaft (solid circular, point loads, constant torque), bearing (basic L10), pulley, roller, frame (UDL simply supported).
- **Verification:** strength/von Mises, fatigue/Goodman, deflection, safety factor summary.
- **Reporting/UI/CLI:** PDF/Excel đọc `SystemAnalysis`; GUI collect input và hiển thị; CLI chạy headless; export JSON/Excel/PDF.
- **Integrations/optimization:** MecEng cross-check tùy chọn; Gmsh/Ansys/SolidWorks là extension points; optimization sàng lọc băng tải/lưới thiết kế.

### B.3 Danh sách lỗi theo mức độ

| ID | Mức | Vị trí | Vấn đề | Trạng thái |
|---|---|---|---|---|
| F-01 | HIGH | `drivetrain/motor.py::select_motor`, `engine.py` | Dòng điện áp dụng `eta_motor` lần hai: `I = P_in/(sqrt(3)*U*eta*PF)` trong khi `P_in` đã là điện đầu vào | Đã sửa; thêm 1 pha/3 pha |
| F-02 | HIGH | `conveyor/resistance.py`, `engine.py` | Lực khởi động chỉ `m_G*v²` (khối lượng vật liệu trên một mét, ngầm t=1 s), không có khối lượng băng toàn dây và quán tính quay; mô men khởi động dùng `F_A*v/omega` | Đã sửa bằng `startup.py`/section `startup_dynamics`; inertias tuỳ chọn |
| F-03 | HIGH | `drivetrain/power_flow.py`, `engine.py` | Imbalance so sánh mô-men đầu ra hộp giảm tốc với mô-men tang, bỏ qua hiệu suất coupling; node/quantity không tách output coupling | Đã sửa; thêm `coupling_output_torque_nm`/quantity |
| F-04 | MEDIUM | `mechanical/pulley.py`, `engine.py` | Khối lượng giả định hình trụ đặc; radial là `T1+T2` đại số, không đúng cho wrap < 180° | Đã sửa: components + inertia + vector sum |
| F-05 | MEDIUM | `engine.py::gear_design` | Thiếu quantity đường kính vòng chia, lực radial/axial; chỉ có lực tiếp tuyến/bền/tiếp xúc | Đã bổ sung quantity |
| F-06 | MEDIUM | `mechanical/bearing.py`, `engine.py` | Chỉ basic L10; không có modified life/load spectrum/reliability | Giới hạn được ghi rõ + warning; chưa mô hình hóa |
| F-07 | MEDIUM | `mechanical/frame.py`, `engine.py` | Chỉ UDL simply supported; không có tải tập trung/tải động/buckling | Giới hạn được ghi rõ + warning; chưa mô hình hóa |
| F-08 | MEDIUM | `mechanical/shaft.py` | Uốn 1 mặt phẳng, torsion constant, bending nominal; chưa có bimoment 2 mặt phẳng/shoulder/keyway chi tiết | Giới hạn được ghi rõ; chưa mở rộng full bimoment |
| F-09 | LOW | `engine.py` (quantity current), `reporting/pdf_report.py` | Công thức hiển thị vẫn ghi `...*eta*PF` trong khi code đã sửa; limitations chưa nêu model mới | Đã sửa công thức/limitations |
| F-10 | LOW | `pyproject.toml`, `README.md`, `REPORT.md`, `results.py`, `pdf_report.py` | Version/README/REPORT còn mốc 1.0.0, test/số trang/17 section cũ | Đã cập nhật |
| F-11 | LOW | `conveyor/resistance.py` | Hàm standalone vẫn có công thức khởi động rút gọn; engine dùng `startup.calculate_startup` | Giữ tương thích API; tài liệu rõ engine dùng model động |
| F-12 | MEDIUM | `drivetrain/motor.py`, `engine.py` | Giả định cố định 3 pha 400 V; không tôn trọng loại nguồn/điện áp được khai báo | Đã thêm `supply_phases`/`supply_voltage_v` |

**Không còn CRITICAL mở.** Các lỗi HIGH F-01/F-02/F-03 đã sửa và có test/benchmark. F-04–F-08 là hạn chế mô hình MEDIUM, được ghi rõ thay vì che giấu.

### B.4 Kiểm tra cấu trúc/đơn vị/xử lý lỗi

- **Trùng lặp/phụ thuộc vòng:** không phát hiện phụ thuộc vòng trong luồng `analyze_system`; `resistance.calculate_resistance` và `startup.calculate_startup` là hai lớp, engine dùng lớp động. Hàm standalone giữ công thức cũ để tương thích API.
- **Đơn vị:** engine dùng SI (m, kg, s, N, N.m, W, Pa); PDF/Excel hiển thị theo unit của quantity. Không phát hiện lỗi đơn vị trong bài mẫu.
- **Ngoại lệ:** Pydantic validate đầu vào; các hàm kỹ thuật raise `ValueError` cho tham số không hợp lệ (start time <= 0, diameter <= 0, efficiency <= 0...); trường hợp không có motor catalog trả `STATUS_ERROR` thay vì crash.
- **GUI/CLI/API:** GUI/CLI dùng cùng engine; test offscreen và CLI pass. GUI không chứa công thức cơ học; chỉ hiển thị quantity.
- **Giới hạn audit:** đây là review mã/benchmark, không phải FEA, không phải kiểm định nhà sản xuất, không phải validation thực nghiệm.

---

## C. Engineering Corrections

### C.1 Dòng điện động cơ — F-01 (HIGH)

- **Vị trí:** `src/conveyor_engineering/drivetrain/motor.py::select_motor`; gọi từ `engine.py`; hiển thị trong `engine.py::motor_selection`.
- **Công thức/logic cũ:** `P_in = P_shaft/eta_m`, rồi `I = P_in*1000/(sqrt(3)*U*eta_m*PF)` — hiệu suất bị áp dụng hai lần.
- **Vấn đề:** dòng tính cao hơn thực tế; có thể chọn bảo vệ/dây dẫn quá lớn hoặc đánh giá sai nhánh khởi động. Không phải lỗi công thức cơ học, nhưng là lỗi đo lường điện.
- **Cách sửa:** `P_e = P_shaft/eta_m`; `I = P_e*1000/(sqrt(3)*U*PF)` cho 3 pha; `I = P_e*1000/(U*PF)` cho 1 pha. Thêm `MotorSpec.supply_phases`, `DriveSpec.supply_voltage_v`, tham số tuỳ chọn `supply_phases` cho `select_motor`.
- **Công thức mới:**
  - 3 pha: `P_e = P_shaft/eta_m`, `I = P_e*1000/(sqrt(3)*U*cos(phi))`.
  - 1 pha: `I = P_e*1000/(U*cos(phi))`.
- **Kiểm chứng:** benchmark 1000 W shaft, motor custom 0.60 kW, eta 0.80, PF 0.85, 400 V, 3 pha: `P_e = 1.25 kW`; `I = 2.122611 A`. Công thức cũ cho 2.653264 A. Test `test_motor_current_does_not_reapply_efficiency` và `test_single_phase_current_uses_single_phase_formula`; test engine 230 V/1 pha `test_engine_supply_phases_and_voltage_are_honoured`.

### C.2 Động lực khởi động — F-02 (HIGH)

- **Vị trí:** `src/conveyor_engineering/conveyor/startup.py` (mới), `engine.py` (section `startup_dynamics`, resistance/motor), `core/data_models.py` (`ConveyorSpec.start_time_s`).
- **Logic cũ:** `f_acceleration = m_G*v²` (chỉ khối lượng vật liệu trên một mét, ngầm t=1 s); `T_acc = F_A*v/omega_motor`; không có quán tính động cơ/hộp/tang/con lăn.
- **Vấn đề:** với băng tải đã nạp đầy, mô hình bỏ qua khối lượng băng/vật liệu trên toàn chiều dài và quán tính quay; có thể dự báo mô men khởi động thấp, motor overload/stall.
- **Cách sửa:** m_eq = (m_belt + m_G)*L; J_mass = m_eq*R²; J_drive = J_pulley + n*J_idler; J_motor_eq = J_m + J_c + J_gb/i²; J_total = J_motor_eq + (J_mass+J_drive)/i². `T_acc = J_total*omega_motor/t_start`; `F_A = (J_mass+J_drive)*v/(R²*t_start)`.
- **Công thức mới:**
  - `a = v/t_start`, `alpha_p = v/(R*t_start)`.
  - `T_acc = J_total*omega_motor/t_start`.
  - `F_A = (J_mass+J_drive)*v/(R²*t_start)` (lực tại băng, gồm khối lượng/quán tính tang+con lăn; không gồm quán tính động cơ/hộp).
  - Quán tính động cơ/hộp/coupling là `None`/0 -> warning và chỉ dùng mass/pulley/roller.
- **Kiểm chứng:** benchmark 10 m, m_belt=10 kg/m, m_G=20 kg/m, R=0.5 m, J_pulley=0.5 kg.m², i=10, 1450 rpm, t=1 s: m_eq=300 kg, J_mass=75 kg.m², J_drive=0.5 kg.m², F_A=302 N, J_total=0.755 kg.m², T_acc=114.642 N.m. Test `test_startup_known_mass_and_inertia`; test zero time `test_startup_rejects_zero_time`; test consistency `test_engine_uses_startup_values_consistently`.
- **Mặc định:** `start_time_s=10`; engine default cho F_A=84.632 N và T_acc=0.843177 N.m (chưa có quán tính động cơ/hộp/coupling, nên có warning). Đây là model quasi-static constant acceleration, không có đàn hồi/slip/soft-starter.

### C.3 Power flow và cân bằng mô-men — F-03 (HIGH)

- **Vị trí:** `src/conveyor_engineering/drivetrain/power_flow.py`, `engine.py::power_flow`.
- **Logic cũ:** `imbalance = T_gearbox_out - T_pulley_req`; không tính `eta_coupling` vào mô-men so sánh; node/quantity không tách output coupling.
- **Vấn đề:** nếu coupling có hiệu suất < 1, so sánh sai thang mô-men; có thể kết luận không cân bằng khi thực ra coupling ra đã khớp.
- **Cách sửa:** `T_coupling_out = T_gearbox_out*eta_coupling`; `imbalance = T_coupling_out - T_pulley_req`; thêm node/quantity “Coupling output torque”; mỗi cấp hiệu suất (stage, coupling) áp một lần.
- **Công thức mới:**
  - `P_motor = P_belt/(eta_gb*eta_coupling)`.
  - `T_coupling_out = T_gearbox_out*eta_coupling`.
  - `imbalance = T_coupling_out - T_pulley_req`; `T_pulley_req = F*R`.
  - Mỗi node power flow phải thỏa `P[kW] = T[N.m]*omega[rad/s]/1000`.
- **Kiểm chứng:** test matched ratio 15.12, pulley 95 rpm, R=0.2 m, F=500 N, eta stage/coupling=0.98 -> imbalance ~0 (<0.5 N.m); test `test_power_flow_power_torque_consistency` kiểm tra P=Tω cho mọi node và tổng loss. Engine default imbalance -0.171 N.m do target ratio 15.184 vs actual 15.12 (chênh lệch nhỏ, không phải lỗi hệ thống).

### C.4 Tang — F-04 (MEDIUM)

- **Vị trí:** `src/conveyor_engineering/mechanical/pulley.py` (`pulley_mass_components`, `drive_pulley`), `engine.py::pulley_design`.
- **Logic cũ:** khối lượng hình trụ đặc `V=pi/4*D²*face` + lagging; radial `T1+T2` đại số.
- **Vấn đề:** hình trụ đặc phóng đại khối lượng/tangential inertia; đại số T1+T2 chỉ đúng cho wrap 180°, sai cho wrap nhỏ hơn (quá tải radial có thể non-conservativeness).
- **Cách sửa:** mass shell ring (annular), 2 end discs (solid), hub cylinder, lagging ring; inertia annular `0.5*m*(Ro²+Ri²)`, solid `0.5*m*r²`; radial `sqrt(T1²+T2²+2*T1*T2*cos(180-wrap))`. Thêm `PulleyMassComponents`, `PulleyResult.mass_components/inertia_kgm2`; `PulleySpec` có `shell_thickness_mm`, `end_disc_thickness_mm`, `hub_diameter_m`, `hub_length_m`.
- **Công thức mới:** như trên; mặc định shell 6 mm, end discs 10 mm, hub 80 mm x 80 mm (giả thiết sơ bộ, không phải bản vẽ nhà máy).
- **Kiểm chứng:** test 120° với T1/T2 từ 1000 N: radial = 2890 N (sum 3287 N), khớp công thức cosin; mass components tổng = shell+discs+hub+lagging; tổng 21.570 kg < hình trụ đặc ~83.3 kg; inertia > 0. Test `test_pulley_vector_load_and_mass_components`; engine default `Pulley mass = 21.570 kg`, `Pulley mass inertia = 0.28683 kg.m²`.

### C.5 Bánh răng/gear quantity — F-05 (MEDIUM)

- **Vị trí:** `engine.py::gear_design`.
- **Cách sửa:** thêm quantity từng tầng: pinion/gear pitch diameter (`d=m*z`), radial force (`F_r=F_t/tan(psi)`), axial force (`F_a=F_t*tan(psi)`, 0 cho spur). Công thức bền/tiếp xúc giữ Lewis/Hertz sơ bộ.
- **Kiểm chứng:** CLI/PDF hiển thị `Stage N radial/axial force`, `Stage N pinion/gear pitch diameter`; không đổi kết quả bền/tiếp xúc cũ.

### C.6 Đầu vào nguồn — F-12 (MEDIUM)

- **Vị trí:** `core/data_models.py` (`DriveSpec.supply_voltage_v`, `MotorSpec.supply_phases`), `drivetrain/motor.py`, `engine.py`.
- **Cách sửa:** engine truyền `voltage_v=spec.drive.supply_voltage_v` và `supply_phases=motor_spec.supply_phases`; quantity “Supply voltage/phases” và tên quantity dòng điện động theo chế độ.
- **Kiểm chứng:** test engine 230 V/1 pha so khớp `I = P_e/(230*PF)`; test 3 pha 400 V so khớp `sqrt(3)`.

### C.7 Báo cáo/tài liệu/version — F-09/F-10/F-11 (LOW)

- Sửa công thức hiển thị dòng điện trong `engine.py` từ `...*eta*PF` sang `...*PF` (3 pha) / `.../(V*PF)` (1 pha).
- Thêm mục “Model limitations” trong PDF: startup inertias, pulley geometry, shaft 1D/bimoment, bearing basic L10, frame UDL, gear preliminary, catalog generic.
- Nâng `pyproject.toml`, `__version__`, `results.engine_version`, PDF header lên 1.1.0; cập nhật README/REPORT; bổ sung `reports/engineering_audit/`.
- Giữ `resistance.calculate_resistance` công thức rút gọn cho API tương thích; engine dùng `startup.calculate_startup`. Tài liệu ghi rõ hai lớp này.

---

## D. Software Architecture

### D.1 Module sửa/tạo

| Module | Thay đổi |
|---|---|
| `conveyor/startup.py` (mới) | `StartupResult`, `calculate_startup`, `idler_mass_and_inertia` |
| `core/data_models.py` | `MotorSpec.supply_phases/inertia_kgm2`, `GearboxSpec.inertia_kgm2`, `CouplingSpec.efficiency/inertia_kgm2`, `DriveSpec.supply_voltage_v`, `ConveyorSpec.start_time_s`, `PulleySpec` geometry components |
| `drivetrain/motor.py` | Sửa dòng điện, 1/3 pha, `supply_phases` trong result/JSON |
| `drivetrain/power_flow.py` | `coupling_output_torque_nm`, imbalance theo coupling output |
| `mechanical/pulley.py` | `PulleyMassComponents`, `pulley_mass_components`, mass/inertia/vector load |
| `engine.py` | Startup trước resistance, dùng startup force/torque; pulley components; gear quantities; warnings; supply voltage/phases; limitations |
| `reporting/pdf_report.py` | Method/limitations, version, công thức dòng điện |
| `README.md`, `REPORT.md` | Cập nhật tính năng/test/page/version/limitations |
| `tests/integration/test_upgrades.py` (mới) | Motor current/single-phase, startup, power flow, pulley, engine consistency |
| `tests/validation/test_benchmarks_upgrade.py` (mới) | Capacity, bearing L10, shaft, power flow P=Tω |

### D.2 Luồng dữ liệu sau nâng cấp

```text
SystemInput (Pydantic)
  -> analyze_system
       -> build_geometry/calculate_capacity
       -> calculate_startup (m_eq, J_mass, J_drive, J_motor_eq, T_acc, F_A)
       -> calculate_resistance (dùng startup.force_acceleration_n cho lực khởi động)
       -> belt tension/selection (T1/T2, F)
       -> power requirement (running force, eta_gb*eta_coupling)
       -> motor selection (T_acc từ startup; dòng điện 1/3 pha)
       -> gearbox/gear (torque/efficiency, quantity radial/axial)
       -> power flow (T_coupling_out, imbalance, P=Tω)
       -> shaft/bearings/pulley/roller/frame
       -> verification/summary
  -> SectionResult/QuantityResult -> PDF/Excel/JSON/UI
```

- **Engine/GUI:** engine không chứa code GUI; GUI chỉ collect/hiển thị. Báo cáo chỉ đọc analysis.
- **Đơn vị:** SI trong engine; unit theo quantity.
- **Dependency:** không thêm dependency mới; vẫn numpy/pydantic, optional PySide6/reportlab/openpyxl/matplotlib.
- **API tương thích:** các field mới có default; `select_motor` thêm tham số tuỳ chọn; `PulleyResult` thêm field/keys nhưng constructor cũ vẫn gọi được với giá trị mặc định? (Lưu ý: `PulleyResult` là dataclass; code cũ tạo trực tiếp có thể cần cập nhật, nhưng internal/engine dùng `drive_pulley`.)
- **Thay đổi dữ liệu:** JSON/Excel có thêm keys `startup_dynamics`, pulley mass components/inertia, supply phases/voltage; không xóa key cũ.

### D.3 Đánh giá kiến trúc

Tách engine/presentation vẫn tốt; `startup.py` là module thuần, test được độc lập. Đoạn xử lý startup đặt trước resistance để resistance dùng lực khởi động động, nhưng power requirement vẫn dùng lực chạy (đúng bản chất). Còn tồn tại: `engine.py` còn dài (~924 dòng), UI là một module 9 trang; tách trang là việc LOW/MEDIUM ở roadmap, không làm bây giờ để tránh rủi ro.

---

## E. Verification Results

### E.1 Tổng kết test

| Chỉ số | Kết quả |
|---|---|
| Test collected | 88 |
| Passed | 88 |
| Failed | 0 |
| Skipped | 0 |
| Thời gian | ~10.6 s |
| Coverage | Không chạy/cấu hình coverage tool; không tuyên bố % coverage |
| Benchmark độc lập | 8 benchmark (4 file test mới + 8 test upgrade; một số test chồng lấn tính chất) |

Lệnh: `.venv/Scripts/python.exe -m pytest -q` -> `88 passed in 10.60s`.

### E.2 Benchmark độc lập

| Benchmark | Đầu vào | Công thức lý thuyết | Kết quả CES | Sai số | Ngưỡng | Nguồn/ghi chú |
|---|---|---|---|---|---|---|
| Năng suất băng tải | 35° trough, rho=1000, v=1, fill=0.05 | Q=3600*A*v*rho*fill/1000 | Khớp | rel ~0 | rel 1e-12 | `test_belt_capacity_hand_calculated` |
| Tuổi L10 bearing | C=30 kN, P=5 kN, n=1000 rpm, p=3 | L10=(C/P)^p*1e6; h=L10/(60n) | 3600 h | 0 | rel 1e-12 | `test_bearing_l10_hand_calculated` |
| Trục uốn/xoắn | L=1 m, P=1000 N giữa span, T=200 N.m, d do thiết kế | M=P*L/4=250 N.m; sb=M/Z; tau=T/Wp; vm=sqrt(sb²+3tau²) | M=249.875 N.m; sb/tau/vm khớp | M rel 5.0e-4; stress rel 1e-12 | M <=0.1%; stress 1e-12 | `test_shaft_bending_torsion_hand_calculated` |
| Power flow P=Tω | ratio 15.12, pulley 95 rpm, R=0.2, F=500 N, eta=0.98 | P=Tω; T_coupling_out=T_gb*eta_c | Mọi node P=Tω; imbalance ~0 | node rel 1e-12; imbalance <0.5 N.m | as stated | `test_power_flow_power_torque_consistency` |
| Dòng điện motor | 1000 W, 0.60 kW custom, eta=0.80, PF=0.85, 400 V, 3 pha | P_e=1.25 kW; I=P_e*1000/(sqrt3*U*PF) | 2.122611 A | 0 | rel 1e-12 | `test_motor_current_does_not_reapply_efficiency`; cũ 2.653264 A |
| Khởi động | 10 m, 10+20 kg/m, R=0.5, Jp=0.5, i=10, 1450 rpm, t=1 s | m_eq=300; J_mass=75; F=(J_mass+J_drive)v/(R²t); T=J_total*omega/t | F=302 N; T=114.642 N.m; J_total=0.755 | 0 | rel 1e-12 | `test_startup_known_mass_and_inertia` |
| Tang 120° | T1/T2 từ 1000 N, wrap 120°, D=0.3, face=0.15 | F_r=sqrt(T1²+T2²+2T1T2cos60) | 2890 N (sum 3287 N) | 0 | rel 1e-12 | `test_pulley_vector_load_and_mass_components` |
| Tính nhất quán engine | Default input | Startup force = resistance/motor; P=Tω; imbalance | 84.632 N; 0.843177 N.m; imbalance -0.171 N.m | ~0 | balance tolerances | `test_engine_uses_startup_values_consistently`, `test_engine_supply_phases...` |

### E.3 Phân biệt loại kiểm thử

- **Unit test:** công thức đơn vị, capacity, resistance, gear/bearing/shaft cơ bản.
- **Integration test:** engine/GUI/CLI/reports/storage/optimization.
- **Regression test:** các test cũ đảm bảo 76 chức năng cũ không bị phá (trong 88).
- **Engineering verification:** benchmark bảng E.2 với đầu vào/công thức/kết quả tham chiếu/ngưỡng.
- **Validation:** chưa có dữ liệu thực nghiệm/nhà máy; benchmark là lý thuyết/độc lập, không phải validation empirical.
- **Edge/invalid:** `start_time=0`, start-up không có quán tính, single-phase, 120° wrap, mass components sum; còn thiếu fuzz/hypothesis cho startup/pulley mới (roadmap).

### E.4 Kiểm thử chưa thực hiện

- Validation thực nghiệm (motor load bank, belt tension/force, bearing life test).
- FEA/modal/buckling cho frame/shaft/pulley.
- So sánh với ISO 5048/DIN 22101 đầy đủ (hệ số địa phương, contour, cleaning).
- Coverage tool, formal mutation testing, performance/load test, visual QA PDF/Excel trên màn hình thật.
- GUI trên display thật/accessibility/multi-user; chỉ offscreen.

---

## F. Before / After Comparison

| Tiêu chí | Trước | Sau |
|---|---|---|
| Độ đầy đủ mô hình | 17 section; startup rút gọn; pulley đặc; gear thiếu radial/axial | 18 section; startup m_eq/J/T/F; pulley components/vector; gear thêm diameter/radial/axial |
| Độ chính xác đã kiểm chứng | 76 test; benchmark hạn chế | 88 test; 8 benchmark độc lập; motor current/startup/power flow/pulley/shaft/bearing/capacity |
| Xử lý dữ liệu | Đơn giản; 3 pha 400 V; inertias không có | Optional inertias, 1/3 pha, voltage; warnings rõ khi thiếu dữ liệu |
| Khả năng mở rộng | Thêm section/manual | `startup.py` tách rời; PulleyMassComponents; API optional fields; sẵn sàng cho 2-plane/bimoment/ISO 281 |
| Độ ổn định | 76 pass; một số formula hiển thị sai | 88 pass; CLI/PDF/Excel/GUI offscreen; kiểm tra P=Tω/imbalance |
| Báo cáo | 11 trang, 10 sheet | 13 trang, 10 sheet; limitations/method rõ hơn |

Không đưa phần trăm cải thiện vì không có phép đo lặp lại/định nghĩa đồng nhất cho “độ đầy đủ” hoặc “độ chính xác”; so sánh trên là định tính/đếm hàm test và cấu trúc.

---

## G. Known Limitations

1. **Start-up:** quasi-static constant acceleration; không có đàn hồi băng, slip, soft-starter current, torque ripple; quán tính động cơ/hộp/coupling là tuỳ chọn, mặc định 0 -> warning.
2. **Tang:** shell/end-disc/hub/lagging là giả thiết sơ bộ/mặc định; không phải bản vẽ nhà máy; inertia dùng mô hình ring/disc đơn giản.
3. **Shaft:** solid circular, simply supported point loads, constant torsion, bending nominal; chưa có bimoment 2 mặt phẳng, stress concentration shoulder/keyway chi tiết, fatigue load spectrum/cycle count; keyway chỉ áp torsion (SF torsion) trong một số kiểm tra.
4. **Bearing:** basic ISO 281 L10 với C/P catalog generic; không có modified life/load spectrum/reliability/luồng dầu/nhiễm bẩn; lubrication/contamination chỉ là limitation.
5. **Frame:** UDL simply supported, section catalog; không có tải tập trung/tải động motor/gearbox, connection/weld, local/global buckling, FEM.
6. **Gear:** module/teeth/forces/Lewis/Hertz sơ bộ; không phải ISO 6336-1/-2 đầy đủ (load/durability/size/factor/life); gear pair quality/alignment/thermal chưa có.
7. **Conveyor:** ba-ổ-lăn xấp xỉ; không có full ISO 5048/DIN 22101 local coefficients, contour/cleaning/idler mass details; capacity phụ thuộc geometry approximation.
8. **Catalog:** motor/bearing/gearbox/section là generic/representative, không phải dữ liệu nhà sản xuất; phải thay trước procurement/final design.
9. **CAD/CAE:** adapter chỉ extension/availability/minimal MSH; không tự sinh STEP/FEM/Ansys result; chưa có solver/round-trip.
10. **Optimization:** sàng lọc băng tải/grid, không multi-objective mass/cost/energy/life, không ràng buộc độ bền/chi phí đầy đủ.
11. **Báo cáo/GUI:** PDF/Excel đã kiểm tra nội dung/số trang/sheet bằng script; chưa có visual QA/accessibility/deployment/installer; GUI chỉ offscreen.
12. **Quy trình:** đã commit/push implementation `9463222`; cập nhật báo cáo trong commit tài liệu tiếp theo; chưa validation thực nghiệm/FEA; chưa coverage tool.

---

## H. How to Run (Windows PowerShell)

```powershell
cd C:\Users\admin\ConveyorEngineeringSystem

# Cài đặt (nếu chưa có venv)
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[all]"

# Test toàn bộ
python -m pytest -q

# CLI headless (dùng module form để tránh lỗi permission console script cũ)
python -m conveyor_engineering.cli `
  --json out\upgrades.json `
  --pdf out\upgrades.pdf `
  --excel out\upgrades.xlsx

# GUI
python -m conveyor_engineering.ui.main

# Ví dụ xuyên suốt
python examples\horizontal_conveyor\example.py
```

- Nếu `ces-calc` bị permission denied, dùng `python -m conveyor_engineering.cli` (đã kiểm tra).
- GUI test offscreen: `QT_QPA_PLATFORM=offscreen python -m pytest -q tests/integration/test_gui.py`.
- Báo cáo/đầu ra mẫu: `out\upgrades.pdf` (13 trang), `out\upgrades.xlsx` (10 sheet), `out\upgrades.json`.
- Giải mã kết quả: `ok` = không error; `warning` = còn cảnh báo/giới hạn; `error` = không thể kết luận. Không hiển thị “PASS” khi thiếu dữ liệu để kết luận.

---

## I. Next Development Roadmap

### CES 1.2 — Advanced Mechanical Design

- Shaft: bimoment 2 mặt phẳng, stress concentration shoulder/keyway, fatigue load spectrum/cycle count, torsional vibration if needed.
- Bearing: variable load/load spectrum, ISO 281 modified life, reliability/lubrication/contamination.
- Frame: point loads/drive loads, weld/connection, global/local buckling, optional FEM handoff.
- Gear: ISO 6336-1/-2 load/durability/size/factor/life, surface durability, alignment/thermal.

### CES 1.3 — Engineering Verification

- Independent benchmark suite mở rộng (startup/pulley/shaft/bearing) với hypothesis/fuzz.
- Sensitivity/uncertainty, tolerance stack, material/load variability.
- Experimental validation plan (load bank, tension/force, bearing life) and report traceability.
- Coverage/mutation/performance/load tests; formal visual QA PDF/Excel.

### CES 1.4 — Multi-objective Optimization

- System mass/cost/energy/life/safety; constraints throughput, tension, drivetrain, strength/deflection.
- Pareto exploration, sensitivity, comparison report; avoid black-box before verifiable model.

### CES 2.0 — CAD/FEM/CAE Integration

- Real STEP/geometry handoff, Gmsh mesh from geometry, Ansys/SolidWorks solver run/result import.
- Digital twin/history, project versioning, validation data management.
- GUI/visual QA, installer/deployment, EN/VI localization.

---

## J. Final Assessment

Thang: 0 = chưa có; 1 = khung chức năng; 2 = tính toán cơ bản; 3 = mô hình tương đối đầy đủ; 4 = đã kiểm chứng benchmark độc lập; 5 = validation thực nghiệm/đối chiếu tham chiếu phù hợp.

| Tiêu chí | Mức độ | Nhận xét |
|---|---:|---|
| Conveyor calculation | 3 | Capacity/resistance/tension/belt selection tương đối đầy đủ; ba-ổ-lăn xấp xỉ, chưa full ISO 5048 local coefficients; benchmark capacity pass |
| Motor & drivetrain | 3 | Motor current/1-3 pha/power flow/startup đã sửa/benchmark; gearbox/gear còn preliminary Lewis/Hertz, chưa ISO 6336 |
| Gearbox | 2 | 2-stage ratio/torque/efficiency/power balance; Lewis/Hertz sơ bộ; chưa load/durability/life ISO 6336 |
| Shaft | 2 | Solid circular, point loads, constant torsion, static/fatigue/deflection; chưa bimoment 2 mặt phẳng/shoulder chi tiết |
| Bearing | 2 | Equivalent load/basic L10/static SF; chưa modified life/load spectrum/reliability |
| Pulley | 3 | Components/inertia/vector load; còn giả thiết hình học sơ bộ, chưa bản vẽ nhà máy |
| Frame | 2 | UDL simply supported/section catalog; chưa point/drive load/buckling/FEM |
| Optimization | 2 | Belt-width screening/grid; chưa multi-objective system/cost/life |
| Verification | 3 | 88 test, 8 benchmark độc lập, edge cases; chưa coverage/FEA/experimental validation |
| GUI | 3 | Chạy offscreen, 9 pages, calculate/export/save/open; chưa visual/accessibility/deployment/multi-user |
| Reporting | 3 | PDF 13 trang/Excel 10 sheet, formula/inputs/limitations; chưa formal visual QA |
| CAE readiness | 1 | Adapter/extension points/minimal MSH; chưa STEP/FEM/solver round-trip |

**Đánh giá tổng:** CES 1.1.0 đạt mức “có mô hình tương đối đầy đủ” cho một số phần (conveyor, motor current/power flow, pulley) và “tính toán cơ bản” cho shaft/bearing/frame/gear/optimization. Không chấm 4/5 vì thiếu validation thực nghiệm/đối chiếu nhà sản xuất/FEA. Các lỗi HIGH đã xử lý; còn MEDIUM limitations được ghi rõ.

### K. Tóm tắt cho người dùng

1. **Đã sửa:** dòng điện không nhân hiệu suất lần hai (1/3 pha, điện áp khai báo); startup dynamics m_eq/J/T/F; power flow so sánh output coupling; pulley mass components/vector; gear quantities; version/docs/limitations.
2. **Đã thêm:** `conveyor/startup.py`, `PulleyMassComponents`/`pulley_mass_components`, `DriveSpec.supply_voltage_v`, `MotorSpec.supply_phases`, tests/benchmarks, `reports/engineering_audit/`.
3. **Chưa hoàn thành:** shaft bimoment 2 mặt phẳng/shoulder chi tiết; bearing modified life/load spectrum; frame point/buckling/FEM; gear ISO 6336 đầy đủ; multi-objective optimization; CAD/FEM thật; validation thực nghiệm; coverage/visual QA.
4. **Test thực tế:** `88 passed in 10.60s`, 0 failed/skipped; CLI exit 0; PDF 13 trang; Excel 10 sheet; GUI offscreen 18 sections, 8 key rows, ok.
5. **Báo cáo:** `reports/engineering_audit/CES_ENGINEERING_UPGRADE_REPORT.md` (file này) và `reports/engineering_audit/findings.md`.
6. **Đề xuất bước tiếp:** CES 1.2 shaft/bimoment + bearing modified life + frame loads/buckling; rồi CES 1.3 verification/experimental plan; sau đó 1.4 optimization/2.0 CAD-FEM. Đã commit/push implementation `9463222`; cập nhật báo cáo trong commit tài liệu tiếp theo.

---

## L. Kiểm tra điều kiện hoàn thành

| Điều kiện | Trạng thái |
|---|---|
| CRITICAL xử lý hoặc lý do rõ | Không còn CRITICAL mở |
| HIGH xử lý hoặc kế hoạch cụ thể | F-01/F-02/F-03 đã sửa; F-12 đã sửa |
| Test suite chạy lại | 88 passed, 0 failed/skipped |
| Benchmark độc lập trong phạm vi | 8 benchmark (capacity, L10, shaft, power flow, motor current, startup, pulley, engine consistency) |
| Bài toán mẫu xuyên suốt | CLI PDF/Excel/JSON exit 0; GUI offscreen ok |
| Báo cáo tại đường dẫn đúng | `reports/engineering_audit/CES_ENGINEERING_UPGRADE_REPORT.md` |
| Hướng dẫn chạy/giới hạn | Mục H/G |
| Không tuyên bố GUI/test/kiểm chứng khi chưa chạy | GUI offscreen đã chạy; test/CLI đã chạy; validation thực nghiệm/FEA chưa chạy và đã ghi rõ |
| Commit/push | Đã commit/push implementation `9463222` lên `origin/master`; cập nhật báo cáo trong commit tài liệu tiếp theo |

**Kết luận:** CES 1.1.0 là bước nâng cấp có kiểm chứng cho các lỗi HIGH và cải tiến mô hình startup/pulley/dòng điện; phù hợp tiếp tục phát triển, không phải thành phẩm chứng nhận.