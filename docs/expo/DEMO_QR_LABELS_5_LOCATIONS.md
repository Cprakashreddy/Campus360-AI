# Campus360 AI — Exhibition 5-Location QR Demo Sheet Setup

To ensure every printed QR label resolves directly to your active Wi-Fi hotspot / exhibition LAN IP rather than hardcoded `localhost`:

1. Determine your active laptop LAN IPv4 address using `ipconfig` (for example `192.168.1.42`).
2. Configure `backend/.env`:
   ```dotenv
   PUBLIC_APP_BASE_URL="http://192.168.1.42:3000"
   ```
3. Launch the demo platform (`.\scripts\start-demo.ps1 -SeedExpoDemo`), sign in at `/management/locations`, and select the following 5 representative synthetic facilities for your printable A4 exhibition sheet (`Print Selected`):

| # | Facility Name | Building / Floor | Room | Type | Sample Code Pattern |
|---|---|---|---|---|---|
| 1 | AI & DS Deep Learning Laboratory | Academic Block B \| 2nd Floor | B-204 | Computer Laboratory | `FAC-B204AD9X` |
| 2 | Computer Science Core Lab | Academic Block A \| 1st Floor | A-102 | Computer Laboratory | `FAC-A102CS4K` |
| 3 | Central Auditorium & Seminar Hall | Academic Block C \| 2nd Floor | C-201 | Seminar Hall | `FAC-C201SH3W` |
| 4 | Central Library Reading Hall | Library Annex \| 1st Floor | LIB-101 | Library | *(from Locations UI)* |
| 5 | Main Block Drinking Water Bay | Main Academic Block \| Ground | G-W01 | Drinking Water Facility | *(from Locations UI)* |

4. Click **Print Selected Labels** -> choose portrait/A4 browser print (`Ctrl+P` -> Save as PDF or print directly on sticky/card stock).
5. Always verify the target host URL printed beneath each QR card matches your current exhibition network IP before cutting or posting labels.
