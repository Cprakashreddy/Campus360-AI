import { ArchitectureSection } from "@/components/landing/ArchitectureSection";
import { BackendStatusCard } from "@/components/landing/BackendStatusCard";
import { HeroSection } from "@/components/landing/HeroSection";
import { RolesSection } from "@/components/landing/RolesSection";
import { WorkflowSection } from "@/components/landing/WorkflowSection";
import { Footer } from "@/components/layout/Footer";
import { Navbar } from "@/components/layout/Navbar";

export default function HomePage() {
  return (
    <div className="flex min-h-screen flex-col bg-white">
      <Navbar />
      <main className="flex-1">
        <HeroSection />
        <WorkflowSection />
        <RolesSection />
        <ArchitectureSection />
        <BackendStatusCard />
      </main>
      <Footer />
    </div>
  );
}
