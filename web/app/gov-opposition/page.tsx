import type { Metadata } from "next";
import GovOppView from "./view";

export const metadata: Metadata = { title: "Gov vs Opposition · Parliament Atlas" };

export default function Page() {
  return <GovOppView />;
}
