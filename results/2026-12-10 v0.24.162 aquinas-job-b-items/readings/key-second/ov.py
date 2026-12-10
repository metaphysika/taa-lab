import sys
from pathlib import Path
from exploratory.aquinas_concept import job_b_items as J, writer_rules as R, writer_check as C
from exploratory.aquinas_concept.matching_table import texts
s=sys.argv[1]; rows,_=texts(Path('C:/t/text11')); rest=[r for a in R.ARMS for r in rows[a]]
by={r['id']:r for r in rest}
for f in J.matches((f'recall-{s}',C.load(f'C:/t/jb-items-2/recall-{s}/items.jsonl'),rest,())): print(f['number'],f['ids'],f['view'],[by[i]['user'] if 'user' in by[i] else by[i] for i in f['ids'][:2]])
