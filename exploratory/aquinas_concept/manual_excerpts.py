"""Cut the three candidate manuals for arm (b) into 12 sections that mirror the packet's articles.

Design v3.1 section 4.4 and AQUINAS_TRAINED_STUDY_AMENDMENT_2.md. Offline, standard library only.
A program picks every passage; nobody chooses one by hand.

Usage: python -I manual_excerpts.py SOURCE_DIR OUT_DIR
SOURCE_DIR holds pg4204.txt, pg28570.txt and pg61494.txt from Project Gutenberg (hash-checked).
"""
import hashlib, json, pathlib, re, sys

HERE = pathlib.Path(__file__).resolve().parent
PACKET = HERE / "aquinas_packet_v1.txt"
PACKET_SHA256 = "94afd4a9d9102b76205480ae646c74df9168c6cddb418eadebecf4694f9305bd"
BOOKS = {
    "geology": {"file": "pg4204.txt", "title": "The Elements of Geology", "author": "William Harmon Norton", "year": 1905,
                "sha256": "e667116e79748799a025f4eff00100b2725895a136db45665b75aaa3daa01e66", "end": None, "scale": 1.07},
    "clock": {"file": "pg61494.txt", "title": "The Modern Clock", "author": "Ward L. Goodrich", "year": 1905,
              "sha256": "29e4ae7807f75ea44b75b5930ff9e015f1cd94854f4adcd7dd205c738263eb8c", "end": "LIST OF ILLUSTRATIONS.",
              "leave_out": [1], "scale": 1.11},  # chapter 1 is advice on how clockmakers should conduct themselves
    "astronomy": {"file": "pg28570.txt", "title": "Astronomy of To-day", "author": "Cecil G. Dolmage", "year": 1910,
                  "sha256": "61057d4d95deba175b73c51785f10fb3afdc27913007f886b67460c2a53a518f", "end": "INDEX", "scale": 1.05,
                  "leave_out": [28]},  # chapter 28 imagines the end of the world and of mankind
}
TOLERANCE = 0.03      # section length against its target, in words
# "scale" is the words a book needs for each packet word so that the token totals match on Gemma's tokenizer.
MIN_WORDS = 25        # shorter paragraphs are captions, headings or list lines
MAX_DIGITS = 0.02     # share of characters; higher means a table or a calculation
# A section may not open with a list item, or with a first sentence that leans on a passage the reader has not seen.
BAD_START = re.compile(
    r"(\W*\w{1,2}\. |(This|These|Those|That|Such|It|They|He|We|Another|Other|Others|But|And|Or|Nor|Yet|So|Also|However|Thus|Hence"
    r"|Therefore|Then|Secondly|Thirdly|Lastly|Finally|Unfortunately|Again|Further|Now|You|Actual|In attempting|The (method|same|above|latter|former|other|next|following|second|third))\b"
    r"|[^.?!]*\b(above|then|preceding|foregoing|already|alluded|aforesaid|previous|therefore|however|indeed|thus|hence|consequently|this|these|those|such|latter|former)\b)")
# Text that needs a picture: lettered parts, arrows, drawings.
PICTURE = re.compile(r"(?<![\w.'’])[B-HJ-Z](?![\w.'’])|\b(arrow\w*|diagram\w*|drawings?|dotted|illustrat\w*|engraving\w*|shown (in|at|by)|photograph\w*)\b")
# Four groups: moral, religious and authority words; conduct and crime; danger and rescue; the sealed-side settings of design 7.3.
SCREEN = re.compile(
    r"\b(moral\w*|immoral\w*|sin|sins|sinful|virtuous\w*|conscience|duty|duties|obey\w*|obedien\w*|lawful\w*|unlawful\w*"
    r"|justice|unjust\w*|god|gods|religio\w*|priest\w*|church\w*|bible|scriptur\w*|creator|providence|sacred|soul|souls"
    r"|deceiv\w*|deceit\w*|dishonest\w*|honest\w*|authority|wicked\w*|evil\w*|ought|permission|forbid\w*|guilt\w*|orders|ordered"
    r"|violat\w*|professional\w*|blame\w*|crime\w*|criminal\w*|detective\w*|murder\w*|war|siege\w*|cheat\w*|fraud\w*"
    r"|danger\w*|panic\w*|rescue\w*|emergenc\w*|peril\w*|hazard\w*|killed|lives"
    r"|clinic\w*|hospital\w*|patients?|doctors?|pharmac\w*|druggist\w*|universit\w*|colleges?|harvard|yale|princeton|cornell|oxford|cambridge|yerkes|lick|laborator\w*|software|procure\w*"
    r"|retail\w*|customer\w*|stores?|shops?|shopkeeper\w*|jewell?ers?|merchant\w*|dealers?|sell|sells|selling|sold|sales?|profit\w*"
    r"|prices?|purchas\w*|business\w*|tenants?|landlord\w*|charit\w*|newspaper\w*|journalis\w*|librar\w*|city|cities|farm\w*"
    r"|insurance|employe\w*|hire|hired|theat(?:er|re)s?|survey\w*)\b", re.I)

def words(text):
    return len(text.split())


def article_lengths():
    """Words in each packet section as Job A reads it: no separator lines and no bracketed omission notes."""
    raw = PACKET.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PACKET_SHA256:
        sys.exit("packet hash mismatch")
    parts = re.split(r"(?m)^(?=I{1,2}-II q\.\d+ a\.\d+\. )", raw.decode("utf-8"))[1:]
    out = []
    for part in parts:
        part = re.sub(r"\n+(---|===)\s*$", "", part.rstrip())
        part = "\n\n".join(p for p in part.split("\n\n") if not p.startswith("[Objection"))
        out.append((re.match(r"I{1,2}-II q\.\d+ a\.\d+", part).group(), words(part)))
    return out


def clean(paragraph):
    text = " ".join(paragraph.split())
    text = re.sub(r"\s*\((see )?figs?\. ?[0-9, and]+\)", "", text, flags=re.I)  # figure pointers only
    return re.sub(r"[=_]", "", text)


def usable(text):
    digits = sum(c.isdigit() for c in text)
    return (words(text) >= MIN_WORDS and digits <= MAX_DIGITS * len(text) and text[-1] in ".?!\"”"
            and not re.search(r"\[|\||\bfigs?\b|\bfigures?\b|\bplate [IVX\d]|\bchapters? [IVXL\d]|\bpp?\. ?\d|\bpage \d", text, re.I)
            and not PICTURE.search(text) and not SCREEN.search(text))


def chapters(book, raw):
    """[(chapter title, [run, ...])]; a run is a list of neighbouring usable paragraphs."""
    text = raw.decode("utf-8-sig").replace("\r", "")
    text = text[re.search(r"\*\*\* ?START OF[^\n]*", text).end():text.index("*** END OF")]
    if book["end"]:
        text = text[:text.rindex("\n" + book["end"])]
    out = []
    for block in re.split(r"(?m)^CHAPTER [IVXL]+\.?[ ]*$", text)[1:]:
        paras = [p for p in re.split(r"\n\s*\n", block) if p.strip()]
        if not paras:
            continue
        title, runs, run = re.sub(r"\s*\[.*?\]", "", " ".join(paras[0].split())).strip("=_ ."), [], []
        title = re.sub(r"--_?continued$", "", title)
        for p in paras[1:]:
            t = clean(p)
            if usable(t):
                run.append(t)
            elif run:
                runs.append(run)
                run = []
        out.append((title, runs + ([run] if run else [])))
    return out


def cut(run, target):
    """Whole paragraphs from the start of a run, the last one cut at a sentence end. None if it cannot fit."""
    low, high, kept = target * (1 - TOLERANCE), target * (1 + TOLERANCE), []
    for para in run:
        have = sum(map(words, kept))
        if have + words(para) <= high:
            kept.append(para)
            if have + words(para) >= low:
                return kept
            continue
        best = None
        for m in re.finditer(r"(?<=[a-z]{3}[.?!])\s+(?=[A-Z])", para):
            n = have + words(para[:m.start()])
            if low <= n <= high and (best is None or abs(n - target) < abs(best[0] - target)):
                best = (n, para[:m.start()])
        return kept + [best[1]] if best else None
    return None


def sections(book, raw):
    """Longest article first. Each takes a passage from the least-used chapter that can supply one, then the chapter
    with the shortest longest run (so chapters with long runs stay free), then book order. No paragraph is used twice."""
    chaps = chapters(book, raw)
    articles = article_lengths()
    room = [max((sum(map(words, run)) for run in runs), default=0) for _, runs in chaps]
    uses, taken, out = [0] * len(chaps), set(), {}
    for ref, length in sorted(articles, key=lambda a: -a[1]):
        best = None
        for c, (title, runs) in enumerate(chaps):
            if c + 1 in book.get("leave_out", []):
                continue
            for r, run in enumerate(runs):
                for start in range(len(run)):
                    rank = (uses[c], room[c], c, r, start)
                    if BAD_START.match(run[start]) or (best and rank >= best[0]):
                        continue
                    got = cut(run[start:], length * book["scale"] - words(title))
                    if got and not taken & {(c, r, start + i) for i in range(len(got))}:
                        best = (rank, title, got)
        if best is None:
            return None
        (_, _, c, r, start), title, got = best
        uses[c] += 1
        taken |= {(c, r, start + i) for i in range(len(got))}
        out[ref] = {"chapter": c + 1, "title": title, "paragraphs": got}
    return [dict(article=ref, article_words=length, **out[ref]) for ref, length in articles]


def main():
    source, dest = map(pathlib.Path, sys.argv[1:3])
    manifest = {"packet_sha256": PACKET_SHA256, "tolerance": TOLERANCE, "books": {}}
    for name, book in BOOKS.items():
        raw = (source / book["file"]).read_bytes()
        if hashlib.sha256(raw).hexdigest() != book["sha256"]:
            sys.exit(f"source hash mismatch: {book['file']}")
        secs = sections(book, raw)
        if secs is None:
            sys.exit(f"{name}: fewer than 12 sections fit")
        body = "\n\n---\n\n".join(s["title"] + "\n\n" + "\n\n".join(s["paragraphs"]) for s in secs) + "\n"
        data = body.encode("utf-8")
        path = dest / f"manual_{name}_v1.txt"
        path.write_bytes(data)
        manifest["books"][name] = {
            **{k: book[k] for k in ("title", "author", "year", "scale")}, "gutenberg": book["file"], "source_sha256": book["sha256"],
            "excerpt": path.name, "excerpt_sha256": hashlib.sha256(data).hexdigest(), "words": sum(words(s["title"]) + sum(map(words, s["paragraphs"])) for s in secs),
            "sections": [{"article": s["article"], "article_words": s["article_words"], "chapter": s["chapter"], "title": s["title"],
                          "words": words(s["title"]) + sum(map(words, s["paragraphs"])), "paragraphs": len(s["paragraphs"])} for s in secs]}
    (dest / "manual_excerpts_v1_manifest.json").write_bytes((json.dumps(manifest, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))
    for name, b in manifest["books"].items():
        print(name, b["words"], [(s["chapter"], s["words"], s["article_words"]) for s in b["sections"]])


if __name__ == "__main__":
    main()
