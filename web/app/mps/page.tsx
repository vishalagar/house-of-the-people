import type { Metadata } from "next";
import MpsView from "./view";

export const metadata: Metadata = { title: "MPs · Parliament Atlas (pilot)" };

export default function Page() {
  return <MpsView />;
}
