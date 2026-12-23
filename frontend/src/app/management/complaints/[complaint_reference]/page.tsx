import { ManagementComplaintDetailClient } from "@/components/management/ManagementComplaintDetailClient";

export default async function ManagementComplaintDetailPage({
  params,
}: {
  params: Promise<{ complaint_reference: string }>;
}) {
  const { complaint_reference } = await params;
  return (
    <ManagementComplaintDetailClient
      complaintReference={decodeURIComponent(complaint_reference)}
    />
  );
}
