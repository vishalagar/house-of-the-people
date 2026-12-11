import type { Metadata } from "next";
import WordsView from "./view";

export const metadata: Metadata = { title: "Words · Parliament Atlas" };

export default function Page() {
  return <WordsView />;
}
