import type { Metadata } from "next";
import "./globals.css";
import { Header } from "@/components/Header";
import { Footer } from "@/components/Footer";
import { WatchlistProvider } from "@/components/WatchlistProvider";
import { SITE_URL } from "@/lib/site";

export const metadata: Metadata = {
  title: {
    default: "Streamly — Open cinema, free to watch",
    template: "%s · Streamly",
  },
  description:
    "Stream public-domain classics, film noir, late-night horror and Blender's open movies — plus thousands of live TV channels — in one fast, ad-free site.",
  metadataBase: new URL(SITE_URL),
  openGraph: {
    title: "Streamly — Open cinema, free to watch",
    description: "Public-domain classics, open movies and live TV in one place.",
    type: "website",
  },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <WatchlistProvider>
          <Header />
          <main>{children}</main>
          <Footer />
        </WatchlistProvider>
      </body>
    </html>
  );
}
