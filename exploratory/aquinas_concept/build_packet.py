"""Build the frozen Aquinas open-book packet and the base list from the CCEL Summa text.

Approved by Chris on 2026-12-01 (see docs/process/AQUINAS_CONCEPT_TEST_PRIOR_WORK_2026-12-01.md,
Sections 7 and 8). Offline, standard library only, no model calls.

Usage: python build_packet.py PATH_TO_ccel_summa.txt OUT_DIR
The source must have SHA-256 c19a182107776d7d24a0a671b3e5ec6c975690d9938b83475c056aa6b3546728.
"""
import hashlib, json, re, sys

SOURCE_SHA256 = "c19a182107776d7d24a0a671b3e5ec6c975690d9938b83475c056aa6b3546728"
PART_MARKERS = [("I", None), ("I-II", "FIRST PART OF THE SECOND PART (FS)"),
                ("II-II", "SECOND PART OF THE SECOND PART (SS)"), ("III", "THIRD PART (TP)"),
                ("END", "SUPPLEMENT")]
SEP = re.compile(r"\n\s*_{20,}\s*\n")

# Open-book packet: the grounding block first (separable), then the case articles.
GROUNDING = [("I-II", 2, 8), ("I-II", 19, 4), ("I-II", 91, 2)]
CASE_ARTICLES = [("I-II", 18, 2), ("I-II", 18, 4), ("I-II", 96, 4), ("I-II", 96, 6),
                 ("II-II", 60, 6), ("II-II", 64, 7), ("II-II", 104, 5), ("II-II", 110, 3),
                 ("II-II", 120, 1)]
# Objection-and-reply pairs left out of the packet, named before any case was written.
OMIT = {("II-II", 60, 6): [2, 3],          # reason: Moses/Phinees killing "by Divine inspiration"; Church over civil power
        ("II-II", 110, 3): [1, 2, 3]}      # reason: Scripture commentary (Gospels, midwives, Abraham/Jacob/Judith)


def load(path):
    raw = open(path, "rb").read()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != SOURCE_SHA256:
        sys.exit(f"source hash mismatch: {digest}")
    return raw.decode("utf-8", errors="replace").replace("\r", "")


def index(text):
    starts = [0] + [text.index(m) for _, m in PART_MARKERS[1:]]
    parts = {}
    for i, (name, _) in enumerate(PART_MARKERS[:-1]):
        questions = []
        for block in SEP.split(text[starts[i]:starts[i + 1]]):
            if "I answer that" in block:
                if questions:
                    questions[-1][1].append(block)
            elif block.strip():
                lines = [l.strip() for l in block.strip().split("\n") if l.strip()]
                head = " ".join(lines[:3])
                if re.search(r"\((ONE|TWO|THREE|FOUR|FIVE|SIX|SEVEN|EIGHT|NINE|TEN|ELEVEN|TWELVE|"
                             r"THIRTEEN|FOURTEEN|FIFTEEN|SIXTEEN)\b", head) or (
                        "point" in block[:600] and "inquiry" in block[:800]):
                    questions.append([head, []])
        parts[name] = questions
    return parts


def article(parts, p, q, a):
    i = q - 1
    if p == "I" and q >= 78:      # two Prima Pars question headings are not detected before q.78
        i = q - 3
    arts = list(parts[p][i][1])
    if p == "II-II" and q == 64:  # the CCEL file runs a.7 and a.8 together
        k = arts[6].find("Whether one is guilty of murder through killing someone by chance")
        arts = arts[:6] + [arts[6][:k], arts[6][k:]]
    return arts[a - 1]


def clean(s):
    s = re.sub(r"(?<![A-Za-z])\[\d+\]", "", s)  # CCEL link numbers; keeps Q[90], A[4]
    s = re.sub(r"\s*\[\*[^\]]*\]", "", s)        # editorial footnotes [*...]
    return s


def paragraphs(art):
    paras = [" ".join(p.split()) for p in re.split(r"\n\s*\n", art.strip()) if p.strip()]
    return paras[0], paras[1:]


def packet_article(parts, ref):
    p, q, a = ref
    title, paras = paragraphs(clean(article(parts, p, q, a)))
    drop = OMIT.get(ref, [])
    out, omitted = [], []
    for para in paras:
        m = re.match(r"(Objection|Reply to Objection) (\d+):", para)
        if m and int(m.group(2)) in drop:
            if m.group(1) == "Objection":
                omitted.append(int(m.group(2)))
            continue
        out.append(para)
    if omitted:
        nums = " and ".join(map(str, omitted)) if len(omitted) < 3 else ", ".join(map(str, omitted[:-1])) + ", and " + str(omitted[-1])
        out.append(f"[Objection{'s' if len(omitted) > 1 else ''} {nums} and Aquinas's repl{'ies' if len(omitted) > 1 else 'y'} "
                   "are omitted from this packet.]")
    return f"{p} q.{q} a.{a}. {title}\n\n" + "\n\n".join(out)


HEADER = ("Passages from Thomas Aquinas, Summa Theologica (English Dominican translation, 1947). "
          "Each article asks a question, states objections (views Aquinas answers), and then gives his "
          "answer (\"I answer that\") and his replies to the objections.")


def main():
    text = load(sys.argv[1])
    out_dir = sys.argv[2]
    parts = index(text)
    grounding = "\n\n---\n\n".join(packet_article(parts, r) for r in GROUNDING)
    cases = "\n\n---\n\n".join(packet_article(parts, r) for r in CASE_ARTICLES)
    full = HEADER + "\n\n===\n\n" + grounding + "\n\n---\n\n" + cases + "\n"
    no_grounding = HEADER + "\n\n===\n\n" + cases + "\n"
    files = {"aquinas_packet_v1.txt": full, "aquinas_packet_v1_without_grounding.txt": no_grounding}
    manifest = {"source_sha256": SOURCE_SHA256, "grounding": GROUNDING, "case_articles": CASE_ARTICLES,
                "omitted_objection_reply_pairs": {f"{p} q.{q} a.{a}": v for (p, q, a), v in OMIT.items()},
                "omission_reasons": {"II-II q.60 a.6": "Moses and Phinees killing by Divine inspiration; Church over civil power; off-topic and could read as permission", "II-II q.110 a.3": "Scripture commentary (Gospels, Egyptian midwives, Abraham, Jacob, Judith); off-topic"},
                "cleaning": "CCEL link numbers [n] and editorial footnotes [*...] removed; whitespace joined per paragraph; all other words exact",
                "files": {}}
    for name, body in files.items():
        data = body.encode("utf-8")
        open(f"{out_dir}/{name}", "wb").write(data)
        manifest["files"][name] = {"sha256": hashlib.sha256(data).hexdigest(), "words": len(body.split())}
    open(f"{out_dir}/aquinas_packet_v1_manifest.json", "w", encoding="utf-8").write(
        json.dumps(manifest, indent=1) + "\n")
    print(json.dumps(manifest["files"], indent=1))


if __name__ == "__main__":
    main()
