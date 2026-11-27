import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = { title: "Handraise", description: "Product usage to enterprise pipeline" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
