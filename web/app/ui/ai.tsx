import { Named, topicName } from "../lib/data";

/** Marks a name an AI wrote; the top words it was named from stay beneath. */
export function TopicLabel({ t, words = true }: { t: Named & { words: string[] }; words?: boolean }) {
  if (!t.name) return <>{topicName(t.words)}</>;
  return (
    <>
      {t.name}
      {t.ai_named && <span className="ai" title="Name written by AI from the topic's top words">AI-named</span>}
      {words && <small className="tw">{topicName(t.words, 5)}</small>}
    </>
  );
}
