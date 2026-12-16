
import type { Metadata } from "next";
import "./globals.css";
import ThemeProvider from "@/components/ThemeProvider";

export const metadata: Metadata = {
  title: "AtmosIQ | Air Quality Intelligence",
  description:
    "Understand the air. Trace the source. Predict the future.",
};

const themeBootstrap = `
  try {
    const saved = localStorage.getItem("atmosiq-theme");
    document.documentElement.dataset.theme =
      saved === "light" || saved === "dark" ? saved : "dark";
  } catch {
    document.documentElement.dataset.theme = "dark";
  }
`;

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body>
        <script dangerouslySetInnerHTML={{ __html: themeBootstrap }} />
        <ThemeProvider>
          {children}
        </ThemeProvider>
      </body>
    </html>
  );
}
