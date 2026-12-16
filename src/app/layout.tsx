
import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "AtmosIQ | Atmospheric Intelligence",
  description:
    "Understand the air. Trace the source. Predict the future. India's atmospheric intelligence platform.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}