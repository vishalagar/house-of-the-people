"use client";

import { useEffect, useState } from "react";

export type Sitting = { date: string; url: string; lok_sabha: number };

export type GapRow = {
  topic: number;
  words: string[];
  government_share: number;
  opposition_share: number;
  gap_points: number;
  government_speech_ids: string[];
  opposition_speech_ids: string[];
};

export type SittingRow = {
  sitting_id: string;
  date: string;
  government_share: number | null;
  government_words: number;
  opposition_words: number;
  government_mps: number;
  opposition_mps: number;
  government_words_per_mp: number | null;
  opposition_words_per_mp: number | null;
  government_speech_ids: string[];
  opposition_speech_ids: string[];
};

export type SigWord = { side: string; rank: number; word: string; z: number; count: number; sitting_ids: string[] };
export type PartyShare = {
  party: string; mps: number; speeches: number; words: number;
  share_of_words: number; words_per_mp: number | null; sitting_ids: string[];
};

export type LokSabha = {
  provisional: boolean;
  sittings: SittingRow[];
  signature_words: SigWord[];
  party_share: PartyShare[];
  topic_gap: GapRow[];
};

export type GovOpp = { note: string; lok_sabhas: Record<string, LokSabha>; sittings: Record<string, Sitting> };

export type SpeechItem = {
  speech_id: string; sitting_id: string; date: string; title: string | null;
  words: number; url: string; topic: number | null;
};

export type Mp = {
  key: string; lok_sabha: number; name: string; party: string;
  constituency: string | null; state: string | null; words: number; speeches: number;
  sittings: number; provisional: boolean; speech_ids: string[]; speech_list: SpeechItem[];
  topics: { topic: number; words: number; label_words: string[] }[];
};

export function useJson<T>(path: string): { data: T | null; error: string | null } {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    fetch(path)
      .then((r) => {
        if (!r.ok) throw new Error(`Could not load ${path} (HTTP ${r.status}). Run atlas export.`);
        return r.json();
      })
      .then(setData)
      .catch((e: Error) => setError(e.message));
  }, [path]);
  return { data, error };
}

export const nf = new Intl.NumberFormat("en-IN");
export const pct = (v: number) => `${(v * 100).toFixed(1)}%`;
export const lsName = (n: number) => (n === 3 ? "3rd Lok Sabha (1962–66 sample)" : "16th Lok Sabha (2014–19 sample)");

export type Sittings = { note: string; sittings: Record<string, Sitting> };

export type Topic = {
  topic: number; size: number; words: string[];
  government_share: number | null; opposition_share: number | null; gap_points: number | null;
  speech_ids: string[]; sitting_ids: string[];
};
export type TopicsFile = { note: string; lok_sabha: number; topics: Topic[] };

export type WordYear = { year: string; lok_sabha: number; provisional: boolean; tokens: [number, number] };
export type WordRow = { w: string; n: [number, number][]; s: number[] };
export type WordsFile = { note: string; years: WordYear[]; sitting_ids: string[]; words: WordRow[] };

export type Leader = {
  lok_sabha: number; key: string; name: string; party: string | null; pm: boolean; office: string;
  words: number; speeches: number; minister_words: number; speech_ids: string[]; sitting_ids: string[];
};
export type LeadersFile = { note: string; lok_sabhas: Record<string, Leader[]> };

export type Finding = {
  kind: "gov_share" | "topic_gap" | "leader"; href: string;
  values: Record<string, unknown>; sitting_ids?: string[]; speech_ids?: string[];
};
export type HomeFile = { note: string; findings: Finding[] };

export const sittingOfSpeech = (speechId: string) => speechId.split("-").slice(0, 4).join("-");

export function SittingLinks({ ids, sittings }: { ids: string[]; sittings: Record<string, Sitting> }) {
  return (
    <div className="ids">
      {ids.map((id) => (
        <a key={id} href={sittings[id]?.url} target="_blank" rel="noreferrer">{sittings[id]?.date ?? id}</a>
      ))}
    </div>
  );
}
