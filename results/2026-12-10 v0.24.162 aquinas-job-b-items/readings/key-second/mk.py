"""python mk.py SET: key-check folder (with source) and a no-text folder for a finished v2 recall set."""
import json, sys, shutil
from pathlib import Path
from exploratory.aquinas_concept import writer_rules as R, writer_check as C
s=sys.argv[1]; items=C.load(f'C:/t/jb-items-2/recall-{s}/items.jsonl')
v=[x for x in R.item_presentation('recall',items,s) if x['order']==0]
d=Path(f'C:/t/jb-key2/{s}'); n=Path(f'C:/t/jb-key2/{s}-notext'); n.mkdir(parents=True,exist_ok=True); d.mkdir(exist_ok=True)
shutil.copy(f'C:/t/jb-items-2/recall-{s}/source.txt',d); shutil.copy('C:/t/jb-key/packet/BRIEF.md',d)
Q={r['number']:r['question'] for r in items}
out=''.join(json.dumps(dict(number=x['number'],options=x['options'],question=Q[x['number']]),ensure_ascii=False)+'\n' for x in v)
for f in (d,n): (f/'view.jsonl').write_text(out,encoding='utf-8',newline='\n')
(n/'BRIEF.md').write_text('''# Reader brief: answer without the text

`view.jsonl` has 120 questions about what a certain text says, with four answers each. You do not have the text. Pick the answer you think is right, from the question, the answers, and what you know. Always pick one.

**Read only the files in this folder.** Use no web search and start no other agent. Write no script that answers for you. Work in batches of 20.

Write `answers.jsonl`, one JSON object per question, in order: {"number": 1, "answer": "A"}.

Reply with the number of answers you wrote.
''',encoding='utf-8')
Path(f'C:/t/jb-key2/{s}.key.json').write_text(json.dumps({x['number']:x['right'] for x in v}))
print(v[0]); 
