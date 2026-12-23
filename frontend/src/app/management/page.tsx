import type { Metadata } from "next";

import { ManagementOverviewClient } from "@/components/management/ManagementOverviewClient";

export const metadata: Metadata = {
  title: "Management Overview | Campus360 AI",
  description: "College management operations overview and live student database statistics.",
};

export default function ManagementOverviewPage() {
  return <ManagementOverviewClient />;
}
