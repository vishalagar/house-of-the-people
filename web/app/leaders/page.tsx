import type { Metadata } from "next";
import LeadersView from "./view";

export const metadata: Metadata = { title: "Leaders · Parliament Atlas" };

export default function Page() {
  return <LeadersView />;
}
