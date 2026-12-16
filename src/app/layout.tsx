
import type { Metadata } from "next";
import "./globals.css";

import ThemeProvider from "@/components/ThemeProvider";
import AtmosphereBackground from "@/components/AtmosphereBackground";
import AtmosIQChat from "@/components/AtmosIQChat";

export const metadata: Metadata = {
  title: "AtmosIQ | Air Quality Intelligence",
  description:
    "Understand the air. Trace the source. Predict the future.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body>
        <ThemeProvider>
          <AtmosphereBackground />
          {children}
          <AtmosIQChat />
        </ThemeProvider>
      </body>
    </html>
  );
}
