# Conveyor Engineering System (CES)

**Conveyor Engineering System (CES)** là một bộ công cụ tính toán thiết kế hệ
thống băng tải ngang, gồm engine tính toán, giao diện PySide6, báo cáo PDF/Excel,
lưu trữ dự án và tối ưu sàng lọc. Mục tiêu là tính liên kết từ thông số băng tải
đến động cơ, hộp giảm tốc, bánh răng, trục, bearing, tang dẫn động/con lăn và
khung, có kiểm nghiệm và truy xuất công thức/giả thiết/nguồn tham chiếu.

Đây là bản 1.1.0 dành cho nghiên cứu và sàng lọc kỹ thuật. **Không dùng thay thế**
thiết bị được chứng nhận, phê duyệt nhà sản xuất hoặc kiểm định pháp lý.

## 1. Tính năng chính

- Năng suất băng tải, tiết diện vật liệu, khối lượng băng/vật liệu trên một mét.
- Lực cản chính, phụ, đặc biệt, lực nâng/leo, lực khởi động và tổng lực cản.
- Lực căng T1/T2 tại tang dẫn động, tỷ số căng, góc ôm và hệ số ma sát.
- Công suất băng tải, công suất trục động cơ, hiệu suất hộp giảm tốc/coupling.
- Chọn động cơ từ catalog generic: công suất định mức, mô-men, mô-men khởi
  động, dòng điện 3 pha 400 V hoặc 1 pha 230 V (ước tính, theo
  `supply_phases` và `supply_voltage_v`).
- Khởi động tương đương: m_eq=(m_belt+m_G)L, J_mass=m_eq*R², J_drive=
  J_pulley+n*J_idler, J_motor_eq=J_m+J_c+J_gb/i², T_acc=J_total*omega/t_start
  và F_A=(J_mass+J_drive)*v/(R²*t_start); quán tính động cơ/hộp/coupling là
  dữ liệu tuỳ chọn.
- Tang: khối lượng shell/end discs/hub/lagging tách riêng; lực radial là tổng
  vector sqrt(T1²+T2²+2*T1*T2*cos(180-wrap)) thay vì mặc định T1+T2.
- Thiết kế hộp giảm tốc 2 tầng, bánh răng trụ, lực ăn khớp, kiểm bền uốn/tiếp
  xúc theo phương pháp Lewis/Hertz sơ bộ, hiệu suất.
- Thiết kế trục: đường kính lặp, mô-men uốn/xoắn, ứng suất tương đương, bền
  mỏi, độ võng, góc xoắn, khớp keyway.
- Chọn bearing, tải trọng tương đương, tuổi thọ L10, hệ số an toàn tĩnh.
- Tang dẫn động/bị động, con lăn đỡ, khoảng cách con lăn, khung kết cấu.
- Kiểm nghiệm độ bền, mỏi, độ võng; tổng hợp cảnh báo/errors.
- Báo cáo PDF (công thức, thay số, intermediate inputs, bảng BOM, charts,
  kết luận) và Excel (Input, từng phần tính toán, Verification Summary, Charts,
  BOM, Notes).
- Giao diện PySide6 gọn 4 trang: Overview, Inputs, Results, Reports; biểu đồ không tải trong giao diện chính.
- Lưu/mở dự án JSON, xuất báo cáo PDF/Excel và lịch sử tính toán SQLite theo nhu cầu.
- Tối ưu sàng lọc băng tải theo chiều rộng và tốc độ; tìm lưới thiết kế.
- Adapter MecEng để đối chiếu von Mises; adapter Gmsh/Ansys/SolidWorks là điểm
  mở rộng có kiểm tra availability, không giả tạo kết quả.

Engine hiện có **18 section** tính toán; mỗi kết quả gồm giá trị, đơn vị, công
thức, inputs, giả thiết, nguồn tham chiếu và trạng thái (`ok`/`warning`/`error`).

## 2. Kiến trúc và phân lớp

```
src/conveyor_engineering/
  core/            units, constants, materials, validation, data_models, results
  specification/   project persistence/history (JSON+SQLite), conveyor input helpers
  conveyor/        geometry, capacity, resistance, startup, belt_tension, belt_selection
  drivetrain/      motor, gearbox, gear, coupling, power_flow
  mechanical/      shaft, bearing, pulley, roller, frame
  verification/    strength, fatigue, deflection, safety_factor
  integrations/    mecheng_adapter, gmsh_adapter, ansys_adapter, solidworks_adapter
  optimization/    sizing (belt width), design_search (width/speed grid)
  reporting/       pdf_report, excel_report, bom, charts (optional)
  ui/              main_window (4 pages), main (console entry)
  engine.py        analysis orchestration, 17 sections, warnings/errors
  cli.py           headless CLI
```

Quy tắc: engine không chứa code GUI; GUI chỉ collect input và hiển thị output;
báo cáo chỉ đọc `SystemAnalysis`; đơn vị SI bên trong, đơn vị hiển thị theo
quantity. `ui/main_window.py` là một module duy nhất cho 9 trang để tránh chia
lay rối khi bản đầu tiên; đây là điểm có thể tách `input_page.py`,
`calculation_page.py`, `results_page.py` ở phiên bản sau nếu cần.

## 3. Cài đặt

Yêu cầu: Python 3.11+ (đã thử **Python 3.14.9**), Windows 11. Dùng virtual
environment.

Windows PowerShell:

```powershell
cd C:\Users\admin\ConveyorEngineeringSystem
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[gui]"
```

Trên bash/WSL (nếu dùng):

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[gui]"
```

Cài đặt theo đúng chức năng để tránh tải thư viện không cần thiết:

- Core/CLI: `pip install -e .` (NumPy, Pydantic).
- Desktop GUI: `pip install -e ".[gui]"` (chỉ bổ sung PySide6).
- Xuất PDF/Excel: `pip install -e ".[report]"` (ReportLab, openpyxl).
- Biểu đồ trong PDF: `pip install -e ".[plot]"` (Matplotlib, tùy chọn).
- Phát triển/kiểm thử: `pip install -e ".[dev]"` (pytest, Hypothesis).
- Cài đầy đủ: `pip install -e ".[all]"` chỉ khi thực sự cần mọi chức năng.

GUI không cần Matplotlib, ReportLab hoặc openpyxl để khởi chạy. PDF vẫn có thể
được xuất không kèm biểu đồ khi chưa cài extra `plot`; biểu đồ là phần tùy chọn.

`mecheng` (repo tham khảo) là optional: nếu cài, engine chạy cross-check von Mises;
nếu không, section verification ghi “skipped” thay vì lỗi. Không sửa repo MecEng.

## 4. Chạy chương trình

### Giao diện desktop

```powershell
ces-conveyor
```

hoặc:

```powershell
python -m conveyor_engineering.ui.main
```

Giao diện gồm 4 trang: Overview, Inputs, Results và Reports. Nhập dữ liệu ở
Inputs (hoặc “Load example”), bấm **Calculate all**; mọi nhóm kết quả được hiển
thị trong một bảng Results. Overview hiển thị thông số chính và cảnh báo.
Reports chứa chức năng xuất PDF/Excel và lưu lịch sử. Giao diện không nhúng
Matplotlib canvas để giảm phụ thuộc và thời gian khởi chạy.

### Ví dụ dùng thử

```powershell
python examples/horizontal_conveyor/example.py
```

Ví dụ dùng băng tải 20 m, 250 t/h, 1.0 m, 1.5 m/s, vật liệu 1600 kg/m3, incline
0, coupling 200 N.m. Kết quả PDF/Excel/JSON được ghi vào
`outputs/horizontal_conveyor/`. Exit code 0 khi calculation OK, 2 khi có error.

### CLI headless

```powershell
ces-calc --pdf report.pdf --excel report.xlsx --json result.json
ces-calc --input project.json --pdf report.pdf --excel report.xlsx
ces-calc --quiet
```

`ces-calc` dùng engine giống GUI; `--json` ghi toàn bộ `analysis.to_dict()`,
`--pdf/--excel` xuất báo cáo. Không có GUI thì vẫn chạy được.

### Tests

```powershell
.venv\Scripts\python.exe -m pytest -q
```

Kết quả hiện tại: **88 passed**, 0 failed (gồm unit, integration, validation,
benchmark độc lập, hypothesis, GUI offscreen, reports, storage, optimization, CLI).
Test GUI dùng
`QT_QPA_PLATFORM=offscreen` nên không cần display.

Nếu chưa cài `mecheng`, test MecEng cross-check sẽ skip; còn khi chạy engine
mặc định mà thiếu MecEng, verification ghi “skipped” thay vì crash.

## 5. Báo cáo PDF và Excel

PDF (bản test 13 trang) gồm:

1. Design inputs.
2. Calculation method and references (ISO 5048/DIN 22101, ISO 281, ISO 6336,
   Shigley, catalog caveats).
3. Calculation results: 18 sections, mỗi section bảng quantity/value/unit/formula/
   status; cảnh báo.
4. Step-by-step substitution: công thức năng suất, lực cản chạy/khởi động, căng
   T1/T2, công suất băng, ứng suất uốn và ứng suất tương đương kèm số thay.
5. Intermediate calculation inputs (JSON có cấu trúc cho từng section).
6. Assumptions, warnings/errors, references.
7. Bill of materials (mass chỉ tính khi CES có dữ liệu; mục không có mass ghi rõ).
8. Charts: resistance/tension, power flow, safety factors (hình PNG embedded).
9. Conclusion/limitations, khóa ký xác nhận.

Excel có 10 sheet: `Input`, `Conveyor Calculation`, `Motor Calculation`,
`Gearbox Calculation`, `Shaft Calculation`, `Bearing Calculation`,
`Verification Summary`, `Charts` (bar chart safety factor), `BOM`, `Notes`.
Mỗi sheet calculation ghi quantity, value, unit, formula, inputs, assumptions,
reference, status.

Lưu ý: PDF/Excel là báo cáo từ lần calculate cuối; nếu sửa input, phải bấm
Calculate lại trước khi xuất.

## 6. Nghiên cứu và tái sử dụng MecEng

Đã nghiên cứu `https://github.com/ryandday/mecheng` (Python, MIT, v0.1.0):
cấu trúc `beam`, `stress`, `shaft`, `bearing`, `gear`, `assembly`, `materials`,
`utils`; đọc API/source/test; không giả định mọi chức năng README đã hoàn chỉnh.
CES triển khai engine độc lập cho các bài toán băng tải/động cơ/hộp giảm tốc và
chỉ dùng MecEng cho cross-check von Mises qua `integrations/mecheng_adapter.py`.
Không copy code MecEng, không sửa repo MecEng. Giấy phép MIT của MecEng được giữ
nếu tái sử dụng; bản MIT của CES ở `LICENSE`.

## 7. Dữ liệu và giới hạn kỹ thuật

- Catalog motor/bearing/gearbox/section là **generic/representative** trong code,
  không phải dữ liệu nhà sản xuất. Thư mục `data/` chỉ là placeholder cho dữ liệu
  thật tương lai. Không có số liệu giả được trình bày như dữ liệu thực.
- Công thức băng tải là mô hình xấp xỉ 3 ổ lăn (three-roll); chọn băng/idler cuối cùng phải
  dùng bảng nhà sản xuất/ISO 5048 đầy đủ với hệ số địa phương.
- Gear dùng Lewis/Hertz sơ bộ, không phải toàn bộ ISO 6336-1/-2 (hệ số load
  dynamic, surface durability, size/factor, life). Bearing dùng ISO 281 basic L10
  với C/P catalog generic; không phải modified life/load spectrum.
- Start-up dùng quasi-static constant acceleration; nếu không cung cấp quán
  tính động cơ/hộp/coupling thì mô hình chỉ dùng khối lượng, tang và con lăn.
  Không mô hình đàn hồi, slip, soft-starter hoặc ripple mô-men.
- Pulley shell/end-disc/hub là giả thiết sơ bộ (mặc định 6/10/80/80 mm), không
  phải bản vẽ nhà sản xuất.
- Shaft fatigue dùng Goodman với giả định phân số alternating và hệ số keyway;
  không có load spectrum/cycle count. Keyway áp dụng cho torsion; bending là
  nominal, chưa có bimoment 2 mặt phẳng/shoulder chi tiết.
- Bearing dùng ISO 281 basic L10; không có modified life/load spectrum/reliability.
- Frame là simply-supported beam UDL với section catalog; không có buckling cục
  bộ, weld, connection, tải tập trung/tải động, hay mô hình FEM.
- Không tự động sinh CAD/STEP/FEM trong 1.0. Gmsh adapter có writer MSH tối giản
  cho explicit points/elements; Ansys/SolidWorks adapter chủ động raise
  `NotImplementedError`/kiểm tra availability, không tạo kết quả giả.
- Optimization là sàng lọc theo mass băng và feasibility, không tối ưu đa mục tiêu
  chi phí/độ bền/trọng lượng toàn hệ.
- GUI đã test offscreen; chưa có installer/deployment, chưa test trên màn hình
  hiển thị thật và người dùng nhiều dự án đồng thời.
- PDF/Excel được kiểm tra bằng sinh file, đếm trang/ảnh và đọc nội dung; chưa có
  QA hình thức theo checklist trình bày.

## 8. Cấu trúc thư mục

```text
ConveyorEngineeringSystem/
  pyproject.toml  README.md  REPORT.md  LICENSE  .gitignore
  src/conveyor_engineering/...
  tests/{unit,integration,validation}/...
  examples/horizontal_conveyor/example.py
  data/{README,materials,motors,bearings,gearboxes}/...
  outputs/ (báo cáo ví dụ; gitignored)
```

`out/` và `outputs/` là output khi thử nghiệm, nằm trong `.gitignore`.

## 9. Triển vọng tiếp theo

1. Nạp catalog CSV/JSON thật của nhà sản xuất, tách generic khỏi dữ liệu kỹ thuật.
2. Mở rộng ISO 6336-1/-2 (load/durability factors, life) và ISO 281 modified life.
3. Fatigue load spectrum/cycle count, keyway/shoulder chi tiết, buckling frame.
4. Tách UI thành input/calculation/results pages, thêm project versioning.
5. Tích hợp Ansys/SolidWorks thật: STEP/geometry handoff, solver run, result
   import; Gmsh mesh từ geometry có kiểm chứng.
6. Tối ưu đa mục tiêu (mass/cost/strength) và báo cáo so sánh phương án.
7. QA trình bày PDF/Excel bằng checklist hình ảnh, thêm localization EN/VI đầy đủ.

## 10. License

MIT xem `LICENSE`. MecEng (nếu dùng) giữ giấy phép MIT của nguồn gốc.