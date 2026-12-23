import type { Metadata } from "next";

import { ReportFacilityClient } from "@/components/student/ReportFacilityClient";

export const metadata: Metadata = {
  title: "Facility Location | Campus360 AI",
  description:
    "Authenticated student QR scan location verification for Campus360 AI.",
};

export default async function ReportFacilityPage({
  params,
}: {
  params: Promise<{ facility_code: string }>;
}) {
  const { facility_code } = await params;
  const decoded = decodeURIComponent(facility_code).trim().toUpperCase();
  return <ReportFacilityClient facilityCode={decoded} />;
}
