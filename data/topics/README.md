# Topic names

`topic_names.csv` names each topic of the shared topic model (`atlas topics`). The names were
written by an AI (Claude) from each topic's top words and a few sample sentences, and the site
marks them "AI-named". To correct one, edit `ai_name`, set `reviewed` to `yes` (the site then drops
the AI tag), and run `uv run atlas publish-site --force` from `pipeline/`. A name is used only
while the topic's first three top words still match `top_words`, so a refit never mislabels.
