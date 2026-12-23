import { StudentComplaintDetailClient } from "@/components/student/StudentComplaintDetailClient";

export default async function StudentComplaintDetailPage({
  params,
}: {
  params: Promise<{ complaint_reference: string }>;
}) {
  const { complaint_reference } = await params;
  return (
    <StudentComplaintDetailClient
      complaintReference={decodeURIComponent(complaint_reference)}
    />
  );
}
