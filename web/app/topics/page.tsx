import type { Metadata } from "next";
import TopicsView from "./view";

export const metadata: Metadata = { title: "Topics · Parliament Atlas (pilot)" };

export default function Page() {
  return <TopicsView />;
}
