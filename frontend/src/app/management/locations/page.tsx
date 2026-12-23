import type { Metadata } from "next";

import LocationManagementWorkspace from "@/components/management/LocationManagementClient";

export const metadata: Metadata = {
  title: "Campus Locations & QR Codes | Campus360 AI",
  description:
    "Manage campus facilities, bulk import locations, and generate printable QR labels.",
};

export default function ManagementLocationsPage() {
  return <LocationManagementWorkspace />;
}
