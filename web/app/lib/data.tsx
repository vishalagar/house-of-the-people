"use client";

import { useEffect, useRef, useState } from "react";

const BASE = "/data/site";

export type Coverage = {
  lok_sabha: number; start: number; end: number | null; total: number; hindi_total: number;
  processed: number; hindi_processed: number; status: "not_loaded" | "partial" | "complete";
  from?: string; to?: string; text?: string; provisional?: boolean; speeches?: number; words?: number;
  linked?: number; linked_ready?: boolean; sides_ready?: boolean; speeches_per_sitting?: number | null;
  words_per_sitting?: number | null; written_share?: number | null; government_share?: number | null;
  needs_review?: number; sitting_ids?: string[];
};
export type CoverageFile = { updated: string; lok_sabhas: Coverage[] };

/** {sitting id: "3-8,10"}: the speeches a figure was counted from. */
export type Cited = Record<string, string>;
export type SittingMap = Record<string, { date: string; url: string; file: string }>;

export type GovOpp = {
  sittings: { sitting_id: string; date: string; government_share: number | null; government_words: number;
    opposition_words: number; government_mps: number; opposition_mps: number;
    government_seqs: string; opposition_seqs: string }[];
  signature_words: { side: string; rank: number; word: string; z: number; count: number; sitting_ids: string[] }[];
  party_share: { party: string; mps: number; speeches: number; words: number; share_of_words: number;
    words_per_mp: number | null; sitting_ids: string[] }[];
};
export type Named = { name?: string | null; ai_named?: boolean };
export type Topic = Named & { topic: number; size: number; words: string[]; government_share: number | null;
  opposition_share: number | null; speeches_by_sitting: Cited };
export type Leader = { key: string; name: string; party: string; pm: boolean; office: string; words: number;
  speeches: number; speeches_by_sitting: Cited };
export type MpRow = { key: string; ls: number; name: string; party: string; seat: string | null; words: number };
export type MpFile = { shards: number; mps: MpRow[] };
export type MpProfile = { key: string; name: string; party: string; constituency: string | null; state: string | null;
  words: number; speeches: number; sittings: number; by_year: Record<string, number>; speeches_by_sitting: Cited;
  longest: { id: string; title: string | null; words: number }[];
  signature: { w: string; z: number; n: number }[]; topics: (Named & { words: string[]; n: number; speeches_by_sitting: Cited })[] };
export type WordsFile = {
  years: { year: number; english: [number, number, number]; hindi: [number, number, number]; lok_sabhas: number[]; provisional: boolean; partial: boolean }[];
  words: { w: string; n: [number, number, number][] }[];
};
export type WordSittings = { sitting_ids: string[]; bits: Record<string, string> };

/** Site JSON. Fetched again when the tab is reopened, so newly processed sittings appear. */
export function useJson<T>(file: string | null): { data: T | null; error: string | null } {
  const [got, setGot] = useState<{ file: string; data: T } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tick, setTick] = useState(0);
  useEffect(() => {
    const seen = () => { if (!document.hidden) setTick((t) => t + 1); };
    document.addEventListener("visibilitychange", seen);
    return () => document.removeEventListener("visibilitychange", seen);
  }, []);
  useEffect(() => {
    if (!file) return;
    let live = true;
    fetch(`${BASE}/${file}`)
      .then((r) => {
        if (!r.ok) throw new Error(`Could not load ${file} (HTTP ${r.status}). Run: atlas publish-site`);
        return r.json();
      })
      .then((data: T) => { if (live) { setGot({ file, data }); setError(null); } })
      .catch((e: Error) => { if (live) setError(e.message); });
    return () => { live = false; };
  }, [file, tick]);
  return { data: got && got.file === file ? got.data : null, error };
}

/** Width of an element, so charts are drawn at real size on phones too. */
export function useWidth<E extends HTMLElement>() {
  const ref = useRef<E>(null);
  const [width, setWidth] = useState(720);
  useEffect(() => {
    if (!ref.current) return;
    const o = new ResizeObserver(([e]) => setWidth(Math.max(260, e.contentRect.width)));
    o.observe(ref.current);
    return () => o.disconnect();
  }, []);
  return { ref, width };
}

/** Which file of a Lok Sabha holds an MP's profile. */
export const shardOf = (key: string, n: number) => [...new TextEncoder().encode(key)].reduce((a, b) => a + b, 0) % n;

const PROPER = new Set(`pakistan india china kashmir odisha orissa kerala bihar tamil nadu andhra pradesh telangana karnataka
mumbai chennai delhi bengal punjab gujarat assam rajasthan maharashtra sikkim goa tripura manipur nagaland mizoram meghalaya
jharkhand chhattisgarh uttarakhand haryana uttar madhya himachal jammu ladakh cuttack mahanadi thiruvananthapuram hyderabad
bangalore lakshadweep puducherry modi narendra gandhi nehru sonia rahul indira congress amma urdu hindi bodo marathi
hindu hindus muslim muslims christian sikh bharat british london america russia nepal bangladesh`.split(/\s+/));
const CAPS = new Set("bsnl mgnrega rbi gst bjp upa nda cbi dna iti rss dmk aiims iit usa npa".split(" "));
/** Names of places and people get their capital back; the counts are made in lower case. */
export const nice = (w: string) => (CAPS.has(w) ? w.toUpperCase() : PROPER.has(w) ? w[0].toUpperCase() + w.slice(1) : w);
/** A topic is named by its most typical words, without near-repeats such as "bank, banking". */
export const topicName = (words: string[], n = 3) =>
  words.filter((w, i) => !words.slice(0, i).some((v) => v.slice(0, 4) === w.slice(0, 4))).slice(0, n).map(nice).join(", ");

/** A topic's AI name where there is one, else its top words. */
export const topicLabel = (t: Named & { words: string[] }, n = 3) => t.name ?? topicName(t.words, n);

export const nf = new Intl.NumberFormat("en-IN");
export const pct = (v: number, digits = 1) => `${(v * 100).toFixed(digits)}%`;
export const ordinal = (n: number) => `${n}${n === 1 ? "st" : n === 2 ? "nd" : n === 3 ? "rd" : "th"}`;
export const lsOf = (sittingId: string) => Number(sittingId.slice(2, 4));
export const dateOf = (sittingId: string) => sittingId.slice(5);
export const sittingOfSpeech = (speechId: string) => speechId.split("-").slice(0, 4).join("-");
export const partyName = (p: string) => (p === "UNVERIFIED" ? "party at the time not verified" : p);
export const years = (c: Coverage) => `${c.start}–${c.end ? String(c.end).slice(2) : "now"}`;

export type Quote = { text: string; speech_id: string; sitting_id: string; date: string; name: string; url: string };
export type Story = {
  years: { year: number; speeches: number; words: number; government_share: number | null; sitting_ids: string[] }[];
  river: { years: number[]; topics: (Named & { topic: number; words: string[]; share: number[]; sitting_ids: string[][] })[] } | null;
  chapters: (Named & { lok_sabha: number; topic?: number; words?: string[]; share?: number; usual?: number; quote?: Quote | null })[];
};
