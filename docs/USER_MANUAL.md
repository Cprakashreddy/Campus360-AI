# Campus360 AI – Student User Manual

**Tagline:** *Scan. Report. Resolve.*

## 1. Reporting an Issue via Room QR Code
1. Open your smartphone's native camera app and scan the Campus360 AI QR sticker posted inside your classroom, laboratory, washroom, or facility.
2. Tap the campus link (`http://<LAN_OR_DOMAIN>/report/FAC-...`).
3. If you are not signed in yet, enter your **College Roll Number** (`e.g. 23AD001`), continue, and enter your **Personal PIN** (your intended location URL is preserved automatically).
4. Review the **Verified Student Identity** and **Registered Campus Location** cards—both are locked server-side to protect integrity. *(Note: QR codes identify registered rooms only and do not verify physical GPS presence. For immediate fire, shock, or personal danger, contact campus emergency security directly.)*
5. Enter a concise **Title** (5–120 chars) and detailed **Description** (10–2000 chars). Optionally click **Suggest Category (Local AI)** for a category recommendation, or pick one manually from the 12 categories.
6. Optionally attach up to **3 JPEG/PNG/WebP photos** (`<= 5 MB` each). EXIF location/camera metadata is stripped automatically upon upload.
7. Click **Submit Complaint** to receive your unique tracking reference (`C360-YYYY-NNNNN`).

## 2. Tracking & Notifications
- Visit `/student` for complaint summary metrics and `/student/complaints` to search by reference or filter by status/category.
- Use the top header **Notification Bell** or `/student/notifications` to review status updates cleanly.
- Visit `/student/help` at any time for concise quick-start help.

## 3. Confirming Resolution or Reopening
When Management resolves your ticket (`Resolved`):
- Open `/student/complaints/<REFERENCE>` to read resolution notes and inspect uploaded resolution photos.
- Select **Confirm Resolution**, choose a **1–5 star rating** + optional comments, and click **Confirm & Submit Feedback** to close your ticket.
- If the problem persists or recurred, select **Issue Not Resolved (Reopen)** with a mandatory explanation. Management is notified immediately while previous repair history remains preserved.
