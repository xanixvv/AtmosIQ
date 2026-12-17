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

const themeInitScript = `
  (function () {
    try {
      var savedTheme = localStorage.getItem("atmosiq-theme");
      var theme = savedTheme === "light" || savedTheme === "dark"
        ? savedTheme
        : "dark";
      document.documentElement.dataset.theme = theme;
    } catch (error) {
      document.documentElement.dataset.theme = "dark";
    }
  })();
`;

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeInitScript }} />
      </head>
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
