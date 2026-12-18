import type { Metadata, Viewport } from "next";
import { Nav } from "@/components/nav";
import { currentLevel } from "@/lib/level";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "We the People", template: "%s · We the People" },
  description: "Everyone in office in Congress and the states, and what they do.",
  appleWebApp: { capable: true, title: "We the People", statusBarStyle: "default" },
};

export const viewport: Viewport = {
  viewportFit: "cover",
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#f5f5f7" },
    { media: "(prefers-color-scheme: dark)", color: "#000000" },
  ],
};

export default async function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body className="min-h-[100dvh] font-sans antialiased">
        <Nav level={await currentLevel()} />
        {children}
      </body>
    </html>
  );
}
