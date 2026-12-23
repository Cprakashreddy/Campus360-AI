import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Annamacharya University, Rajampet | Campus360 AI — QR Complaint System",
  description:
    "Scan. Report. Resolve. QR-based online campus complaint and maintenance platform for Annamacharya University, Rajampet connecting students and college management.",
  icons: {
    icon: "/images/annamacharya-logo.png",
  },
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="min-h-full flex flex-col bg-white text-slate-900">
        {children}
      </body>
    </html>
  );
}
