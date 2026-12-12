# Aquinas pilot (a), rerun with the stability remedy, 2026-12-11 to 12

Kaggle kernel metaphysika/aquinas-pilot-a-3b57a344e619, pushed once at 23:36 UTC on 2026-12-11, ended COMPLETE after 12,167 seconds.
Approved at bc2288b551ddf6cb6efe77ffc0daaaeea6fef9a5, corpus 87b6d0666bac282965070d6049a672cd32d9b5c7b03359a5c1cafafdcf9d7911,
binding bb13f30a32054359dfc0b3fb517cb8f0fcc07c91af4174f56870fafb7baadd68. Remedy used: stability (lr 1e-4, 14-step warmup).

Result (score.json): **stability failed again.** Ability fell from 100 to 92 (limit: at most 5 fewer). Skipped updates 4 (limit 8).
Format passed (0 of 100 invalid twice). Surprise fell on all 96 records under both readings. Design 8.2: stop and report to Chris.

ability_by_kind.txt is a look made after the result. It decides nothing. Its numbers are right answers, questions, and median reply tokens.

Left out on purpose: the trained adapter and the eight Kaggle checkpoints (private), and the corpus.
Adapter hashes are in report.json. SHA256SUMS covers every file here.
