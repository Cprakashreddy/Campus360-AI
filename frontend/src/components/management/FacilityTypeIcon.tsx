import {
  Bath,
  BedDouble,
  BookOpen,
  Briefcase,
  Building2,
  Car,
  Coffee,
  Cpu,
  Droplets,
  FlaskConical,
  GraduationCap,
  MapPin,
  Mic,
  Trophy,
  type LucideIcon,
} from "lucide-react";

const ICON_MAP: Record<string, LucideIcon> = {
  Classroom: GraduationCap,
  "Computer Laboratory": Cpu,
  "Engineering Laboratory": FlaskConical,
  Library: BookOpen,
  Washroom: Bath,
  "Seminar Hall": Mic,
  Canteen: Coffee,
  Hostel: BedDouble,
  Auditorium: Building2,
  "Sports Facility": Trophy,
  "Drinking Water Facility": Droplets,
  "Parking Area": Car,
  "Administrative Office": Briefcase,
  Other: MapPin,
};

export function FacilityTypeIcon({
  facilityType,
  className = "h-4 w-4",
}: {
  facilityType: string;
  className?: string;
}) {
  const Icon = ICON_MAP[facilityType] ?? MapPin;
  return <Icon className={className} aria-hidden="true" />;
}
