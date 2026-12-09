# แผนเตรียมตัว GeTH Hackathon 2027

- **งาน:** Genomics Thailand Hackathon 2027 (`50K GENOMES`, คณะแพทยศาสตร์ มช.)
- **วันจัดงาน:** 7–12 กุมภาพันธ์ 2027 @ เชียงใหม่
- **ปิดรับสมัคร:** **19 ธันวาคม 2026**
- **หน้าสมัคร:** https://gh27.bat.or.th/apply/

---

## 1. Checklist เอกสารสมัคร (Section 6)

ต้องเตรียมไฟล์ PDF แค่ **2 ไฟล์**:
- [ ] **CV (PDF ไม่เกิน 2 หน้า)** — ใส่ทักษะและโปรเจกต์นี้ลงไป (กรรมการตรวจเทียบ Skills กับ CV)
- [ ] **GCP / Human Subjects Protection Certificate (PDF)** — วันหมดอายุต้องเลย **12 กุมภาพันธ์ 2027**
  - ม.ธรรมศาสตร์ (เร็ว): https://www.med-tu.org/GCP_HSP/
  - วช. / NECAST (อายุ 3 ปี): https://elearning-necast.nrct.go.th/
  - NIDA CTN GCP (ENG, อายุ 3 ปี): https://gcp.nidatraining.org/
  - CITI Program (เลือกสังกัด Chiang Mai University): https://about.citiprogram.org/

ลิงก์เสริม (ไม่บังคับ แต่ช่วยคะแนน):
- [ ] **Public code / portfolio link** — ลิงก์ GitHub ของโปรเจกต์นี้

---

## 2. กฎสำคัญของงาน (จาก `/terms/` และ `/apply/`)

- **ห้ามใช้ข้อมูลจริงในโปรเจกต์เตรียมตัว:** ใช้เฉพาะ **Synthetic / Mock Data** หรือ Public aggregate data เท่านั้น
- **ห้ามนำข้อมูลจากระบบปิด (SDE) ออกภายนอก:** รวมถึงห้ามคัดลอก แคปหน้าจอ หรือส่งข้อมูลจาก SDE เข้าแอปแชท/Cloud AI ภายนอก
- **การเขียนคำตอบในฟอร์ม (Q1–Q4):** ห้ามใส่ชื่อตัวเอง ชื่ออาจารย์ที่ปรึกษา หรือชื่อสถาบันลงในคำตอบข้อเขียน

---

## 3. แผนพัฒนาโปรเจกต์ (4 สัปดาห์)

### สัปดาห์ที่ 1 (18–25 พ.ย. 2026): GCP + Pipeline Foundation (`pipeline/`)
- [ ] ลงเรียนและสอบเก็บใบเซอร์ GCP ให้ได้ไฟล์ PDF
- [ ] สร้างสคริปต์เสก **Synthetic VCF** (ข้อมูลจำลองสำหรับเทสต์)
- [ ] ทำสคริปต์ QC (`bcftools` / `PLINK 2` / Python) + คำนวณพิกัด PCA
- [ ] ทำ **Airlock Validator** (ตรวจจับไม่ให้ข้อมูลระดับรายบุคคลหลุดออกนอกไฟล์สรุป)
- [ ] ห่อด้วย **Nextflow** (หรือ Snakemake) + **Dockerfile**

### สัปดาห์ที่ 2 (26 พ.ย. – 2 ธ.ค. 2026): Backend API + Web Dashboard (`api/`, `web/`)
- [ ] ทำ **Beacon-style REST API** (Query เฉพาะยอดรวมเชิงสถิติ + ข้อมูลเทียบ ClinVar/gnomAD)
- [ ] ทำหน้าเว็บ Dashboard (Vite + Tailwind + D3/Plotly) แสดงกราฟ QC และ PCA
- [ ] เพิ่มส่วน **LLM Report Generation** (สรุปสถิติเป็นภาษาคนเข้าใจง่าย)

### สัปดาห์ที่ 3 (3–9 ธ.ค. 2026): Integration + CI Testing
- [ ] เชื่อมต่อระบบด้วย `docker-compose.yml`
- [ ] ตั้ง **GitHub Actions CI** (รันเทสต์ Pipeline + API อัตโนมัติ)
- [ ] อัปขึ้น GitHub พร้อม `README.md` และภาพ Screenshot

### สัปดาห์ที่ 4 (10–19 ธ.ค. 2026): สมัครจริง
- [ ] อัปเดต **CV (ไม่เกิน 2 หน้า)**
- [ ] ร่างและตรวจคำตอบ **Q1–Q4** (Track F / Track G)
- [ ] กดยื่นใบสมัครก่อน **19 ธันวาคม 2026**
