import type { Metadata } from "next";
import { Fraunces, IBM_Plex_Sans } from "next/font/google";
import Link from "next/link";
import Nav from "./nav";
import "./globals.css";

const fraunces = Fraunces({ subsets: ["latin"], weight: ["500", "700"], variable: "--font-fraunces" });
const plex = IBM_Plex_Sans({ subsets: ["latin"], weight: ["400", "500", "600"], variable: "--font-plex" });

export const metadata: Metadata = {
  title: "Parliament Atlas (pilot)",
  description: "How Lok Sabha debates changed: pilot sample of the 3rd and 16th Lok Sabha.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className={`${fraunces.variable} ${plex.variable}`}>
      <body>
        <header className="site">
          <div className="wrap mast">
            <Link className="brand" href="/gov-opposition">Parliament <b>Atlas</b></Link>
            <Nav />
          </div>
          <div className="note">
            <div className="wrap">
              <b>Pilot sample.</b> 55 sittings of the 3rd Lok Sabha (1962–66) and 73 of the 16th
              (2014–19). 1960s text is provisional OCR. Numbers will change as the full archive is added.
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
