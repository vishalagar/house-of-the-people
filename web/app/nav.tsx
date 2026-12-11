"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const LINKS = [
  { href: "/", label: "Home" },
  { href: "/gov-opposition", label: "Gov vs Opposition" },
  { href: "/topics", label: "Topics" },
  { href: "/words", label: "Words" },
  { href: "/leaders", label: "Ministers" },
  { href: "/mps", label: "MPs" },
  { href: "/coverage", label: "Coverage" },
];

export default function Nav() {
  const path = usePathname();
  return (
    <nav className="main" aria-label="Pages">
      {LINKS.map((l) => (
        <Link key={l.href} href={l.href} aria-current={path === l.href ? "page" : undefined}>
          {l.label}
        </Link>
      ))}
    </nav>
  );
}
