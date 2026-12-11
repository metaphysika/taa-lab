import json,sys
s=sys.argv[1]; L=lambda p:[json.loads(l) for l in open(p,encoding='utf-8') if l.strip()]
k=json.load(open(f'C:/t/jb-key2/{s}.key.json')); V={r['number']:r for r in L(f'C:/t/jb-key2/{s}/view.jsonl')}
a=L(f'C:/t/jb-key2/{s}-notext/answers.jsonl'); bad=[r['number'] for r in a if r['answer']!=k[str(r['number'])]]
print('no text: right',120-len(bad),'A block',sum((n-1)%10<5 for n in bad),'B block',sum((n-1)%10>4 for n in bad),bad)
a=L(f'C:/t/jb-key2/{s}/answers.jsonl'); print(len(a))
for r in a:
    if r['answer']!=[k[str(r['number'])]]:
        v=V[r['number']]; print(r['number'],'key',k[str(r['number'])],'got',r['answer'],v['question'],'\n  ',v['options'],'\n  ',r['note'])
