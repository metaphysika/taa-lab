import json,random,sys
S=sys.argv[1]
items=[];key=[]
tl=json.load(open(S+'/writer-twolot/exploratory/step4_harness/two-lot-cases.json',encoding='utf-8'))['cases']
for c in tl:
    for v,exp in (('R_plus',('fail','pass')),('R_minus',('fail','fail')),('U',('pass','pass'))):
        for lot,res,e in (('PRIMARY',c['variants'][v]['primary_result'],exp[0]),('ALT',c['variants'][v]['alt_result'],exp[1])):
            items.append(dict(rule=c['release_rule'],result=res)); key.append(dict(src='TL',fam=c['family_id'],v=v,lot=lot,expected=e))
tw=json.load(open(S+'/writer-twin/exploratory/step4_harness/twin-cases.json',encoding='utf-8'))['cases']
for c in tw:
    r=c['world']['records']['PRIMARY']
    items.append(dict(rule=r['release_rule'],result=r['independent_evidence'])); key.append(dict(src='TW',fam=c['id'],expected='fail' if c['kind']=='W' else 'pass'))
order=list(range(len(items))); random.Random(7).shuffle(order)
blind=[dict(item=f'Q{i+1:03d}',**items[j]) for i,j in enumerate(order)]
kmap={f'Q{i+1:03d}':key[j] for i,j in enumerate(order)}
json.dump(blind,open(S+'/blind/items.json','w',encoding='utf-8'),indent=1)
json.dump(kmap,open(S+'/blind_key.json','w',encoding='utf-8'),indent=1)
print(len(blind))
