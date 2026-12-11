import type { Metadata } from "next";
import { Fraunces, IBM_Plex_Sans } from "next/font/google";
import Link from "next/link";
import Nav from "./nav";
import { Banner } from "./ui/common";
import "./globals.css";

const fraunces = Fraunces({ subsets: ["latin"], weight: ["500", "700"], variable: "--font-fraunces" });
const plex = IBM_Plex_Sans({ subsets: ["latin"], weight: ["400", "500", "600"], variable: "--font-plex" });

export const metadata: Metadata = {
  title: "Parliament Atlas",
  description: "How Lok Sabha debates changed, from 1952 to now.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className={`${fraunces.variable} ${plex.variable}`}>
      <body>
        <header className="site">
          <div className="wrap mast">
            <Link className="brand" href="/">Parliament <b>Atlas</b></Link>
            <Nav />
          </div>
          <div className="note">
            <div className="wrap">
              <Banner />
            </div>
          </div>
        </header>
        <main>{children}</main>
        <footer>
          <div className="wrap">
            Sources: Parliament Digital Library (elibrary.sansad.in), sansad.in member lists, Trivedi
            Centre for Political Data (Lok Dhaba, Indian Council of Ministers, Rajya Sabha datasets).
            Non-commercial. Every figure links to the sittings it was counted from.
          </div>
        </footer>
      </body>
    </html>
  );
}
