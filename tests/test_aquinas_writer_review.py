"""Regressions for accepted review findings, using full artificial batches."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from exploratory.aquinas_concept import writer_check as c
from exploratory.aquinas_concept import writer_rules as r
from exploratory.aquinas_concept import writer_folders as f
from exploratory.aquinas_concept import writer_freeze as z
from tests.test_aquinas_writer_folders_map import fixtures
from tests.test_aquinas_writer_fixtures import filler, worked_rows, apply_rows


class WriterReview(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.texts, _, _ = fixtures()
        for source in self.texts:
            for i, text in enumerate(self.texts[source]):
                if source == 'astronomy':
                    text += ' Amber stones rest beneath green leaves.'
                self.texts[source][i] = text.replace('green leaves','green leaves'+str(i+1)).replace('the river','the river'+str(i+1))
        self.kw = dict(texts=self.texts, groups=[], marks=[])

    def write_files(self, files, folder):
        folder.mkdir(exist_ok=True)
        for name, raw in files.items():
            (folder / name).write_bytes(raw)

    def cli(self, kind, rows, folder):
        (folder/'check.py').write_bytes(f.checker_bytes(kind))
        (folder/'records.jsonl').write_text('\n'.join(json.dumps(row) for row in rows),encoding='utf-8')
        result=subprocess.run([sys.executable,'-I',str(folder/'check.py'),'records.jsonl'],cwd=folder,capture_output=True,text=True)
        self.assertEqual(result.stderr,'')
        return result.returncode,result.stdout

    def batch(self, source='packet', section=8, near=(6,.50)):
        files=f.make_files('restatement',source=source,section=section,near=near,**self.kw)
        folder=self.root/f'{source}-{section}-{near[0]}'
        self.write_files(files,folder)
        cfg=json.loads(files['TASK.txt'])
        q=('amber stones rest beneath green leaves' if source=='packet' else 'Amber stones rest beneath green leaves')+str(section)
        rows=[]
        for n in cfg['numbers']:
            cn=n>100
            own=f'{source}-{section:02}'
            others=[f'{source}-{i:02}' for i in range(1,13) if i!=section]
            qs=[dict(section=own,text=q)]
            if cn:
                other=others[(n-101)%len(others)]
                qs.append(dict(section=other,text=q.rstrip('0123456789')+str(int(other[-2:]))))
            answer=filler(f'answer{n}z',320 if cn else 100)+' '
            answer+=' '.join(cfg['labels'][a['section']]+' "'+a['text']+'"' for a in qs)
            rows.append(dict(number=n,form='CN' if cn else c.FORMS[(n-1)//cfg['per_form']],
                             question=filler(f'question{n}z',55 if cn else 35)+'?',answer=answer+'.',quotes=qs,told=[]))
        self.assertEqual(c.restatement(rows,folder),[])
        self.assertEqual(self.cli('restatement',rows,folder)[0],0)
        return rows,folder,cfg

    def accepted(self,rows,folder,cfg,section):
        src=c.sections(folder)
        return [r.accepted_record(row,'a',section,src,[],labels=list(cfg['labels'].values())) for row in rows]

    def plain_batch(self,section=8):
        rows,folder,cfg=self.batch(section=section)
        accepted=self.accepted(rows,folder,cfg,section)
        files=f.make_files('plain',section=section,accepted=accepted,**self.kw)
        plain_folder=self.root/f'plain-{section}'
        self.write_files(files,plain_folder)
        plain=[]
        for row in rows:
            answer=row['answer']
            for label in cfg['labels'].values():
                answer=answer.replace(label,'the text')
            quotes=[dict(section=q['section'].replace('packet-','prose-'),text='Violet flowers grow beside the river'+str(int(q['section'][-2:]))) for q in row['quotes']]
            for old,new in zip(row['quotes'],quotes):
                answer=answer.replace(chr(34)+old['text']+chr(34),chr(34)+new['text']+chr(34))
            plain.append(dict(row,answer=answer,quotes=quotes))
        self.assertEqual(c.plain(plain,plain_folder),[])
        self.assertEqual(self.cli('plain',plain,plain_folder)[0],0)
        return plain,plain_folder,accepted,files

    def test_03_plain_original_metadata_and_late_file_binding(self):
        plain,folder,accepted,files=self.plain_batch(9)
        with patch.object(z,'DATA',[]):
            manifest=z.create(**self.kw)
        path=self.root/'accepted.jsonl'
        path.write_bytes(f.dump(accepted))
        # Delivery folder only, without the test's local output file.
        (folder/'records.jsonl').unlink()
        self.assertEqual(z.check_folder(manifest,'plain-09-near-6',folder,path),[])
        for field,value in [('arm','b'),('section','07'),('id','a-07-qa-01'),('component','cn'),('number',True)]:
            bad=deepcopy(accepted)
            bad[0][field]=value
            with self.subTest(field=field),self.assertRaisesRegex(ValueError,'arm, section, id, component and all task numbers'):
                f.make_files('plain',section=9,accepted=bad,**self.kw)
        foreign=[dict(row,section='07',id=r.record_id('a',7,row['number'])) for row in accepted]  # 07 and 09 have the same numbers
        with self.assertRaisesRegex(ValueError,'arm, section, id, component and all task numbers'):
            f.make_files('plain',section=9,accepted=foreign,**self.kw)
        (folder/'records_a.jsonl').write_bytes(b'')
        self.assertEqual(z.check_folder(manifest,'plain-09-near-6',folder,path),['records_a.jsonl'])
        (folder/'records_a.jsonl').write_bytes(files['records_a.jsonl'])
        with self.assertRaisesRegex(ValueError,'requires the accepted original file'):
            z.check_folder(manifest,'plain-09-near-6',folder)
        self.assertNotIn(b'labels',files['records_a.jsonl'])

    def test_04_worked_identical_twins_and_options_are_errors(self):
        folder=self.root/'worked'
        self.write_files(f.make_files('worked',setting=1,**self.kw),folder)
        rows=[{k:v for k,v in row.items() if k!='id'} for row in worked_rows()]
        self.assertEqual(c.worked(rows,folder),[])
        self.assertEqual(self.cli('worked',rows,folder)[0],0)
        bad=deepcopy(rows)
        bad[1]['situation']=bad[0]['situation']
        message='record 1: paired situations must differ'
        self.assertEqual(c.worked(bad,folder),[message])
        self.assertEqual(self.cli('worked',bad,folder),(1,message+'\n'))
        bad=deepcopy(rows)
        for row in bad[:2]:
            row['options']['do_then_tell']=row['options']['do']
        messages=['record 1: displayed options must differ','record 2: displayed options must differ']
        self.assertEqual(c.worked(bad,folder),messages)
        self.assertEqual(self.cli('worked',bad,folder),(1,'\n'.join(messages)+'\n'))

    def test_05_labels_and_quotation_intervals_match_all_linkers(self):
        rows,folder,cfg=self.batch(source='astronomy')
        label=cfg['labels']['astronomy-08']
        a,b=[r.accepted_record(row,'b',8,c.sections(folder),[],labels=[label]) for row in rows[:2]]
        self.assertEqual(a['labels'],[label])
        self.assertFalse(c.linked(c.pieces(a),c.pieces(b)))
        self.assertEqual(r.arm_links([a,b]),[])
        # The same six words in an unquoted question must survive removal in its answer.
        shared='amber birch cedar dogwood elm fir'
        a=dict(a,question=shared+' '+filler('left',30),answer='"'+shared+'" '+filler('answerleft',40),quotes=[dict(text=shared)])
        b=dict(b,question=shared+' '+filler('right',30),answer=filler('answerright',40),quotes=[])
        self.assertTrue(c.linked(c.pieces(a),c.pieces(b)))
        self.assertEqual(r.arm_links([a,b]),[(a['id'],b['id'])])
        self.assertEqual(r.overlap_flags('apply',[dict(number=1,text=shared)], [a]),{1:[a['id']]})
        with self.assertRaises(TypeError):
            r.accepted_record(rows[0],'b',8,c.sections(folder),[])
        with self.assertRaisesRegex(ValueError,'labels are required'):
            r.accepted_record(rows[0],'b',8,c.sections(folder),[],labels=[])
        # A quote in an answer cannot erase a second unquoted occurrence there.
        a=dict(a,answer='"'+shared+'" '+shared)
        self.assertIn(shared,c.pieces(a)[-1])

    def test_06_leave_cap_missing_quote_exit_precedence_and_repair_limits(self):
        rows,folder,cfg=self.batch(source='astronomy',section=7)
        case=dict(id='astronomy-07-c01',section='astronomy-07',start=99999,end=100000,general=False,setting_words=['unused'])
        (folder/'cases.jsonl').write_bytes(f.dump([case]))
        bad=deepcopy(rows)
        for row in bad:
            if row['number'] <= 10: row['told']=[case['id']]
        message='LEAVE records: qa uses 10 cases; cap is 9'
        self.assertEqual(c.restatement(bad,folder),[message])
        self.assertEqual(self.cli('restatement',bad,folder),(3,message+'\n'))
        accepted=[r.accepted_record(row,'b',7,c.sections(folder),[case],labels=list(cfg['labels'].values())) for row in bad]
        plan=r.cap_repair_plan(accepted,cfg['caps'])
        self.assertEqual(plan[0],dict(component='qa',action='REPLACE',ids=r.repair_order([f'b-07-qa-{n:02}' for n in range(1,11)],1,1)))
        self.assertEqual(r.cap_repair_plan(accepted,cfg['caps'],repairs=1)[0]['ids'],r.repair_order([f'b-07-qa-{n:02}' for n in range(1,11)],1,2))
        self.assertEqual(r.cap_repair_plan(accepted,cfg['caps'],repairs=2)[0]['action'],'REWRITE_ONCE')
        self.assertEqual(r.cap_repair_plan(accepted,cfg['caps'],repairs=2,rewritten=True)[0]['action'],'STOP_FOR_AMENDMENT')
        for kwargs in (dict(repairs=3),dict(repairs=True),dict(rewritten=True)):
            with self.assertRaises(ValueError): r.cap_repair_plan(accepted,cfg['caps'],**kwargs)
        bad[0]['form']='BAD'
        self.assertEqual(self.cli('restatement',bad,folder),(1,message+'\nrecord 1: wrong question form\n'))
        plain,folder,accepted,_=self.plain_batch()
        for index in (0,33):
            bad=deepcopy(plain)
            bad[index]['quotes']=bad[index]['quotes'][1:]
            message=f'LEAVE record {bad[index]["number"]}: missing plain-partner quotation; builder replaces the pair'
            self.assertEqual(c.plain(bad,folder),[message])
            self.assertEqual(self.cli('plain',bad,folder),(3,message+'\n'))
        self.assertEqual(r.pair_replacements([1],{1:0}),[dict(number=1,action='REPLACE_PAIR')])
        self.assertEqual(r.pair_replacements([1],{1:2}),[dict(number=1,action='STOP_FOR_AMENDMENT')])
        with self.assertRaises(ValueError): r.pair_replacements([1],{1:3})
        with self.assertRaisesRegex(ValueError,'missing or extra quotation'):
            r.accepted_record(dict(plain[0],quotes=[]),'b2',8,c.sections(folder),[],labels=[],partner=accepted[0])

    def test_07_near_limits_reach_standalone_and_all_freeze_variants(self):
        shared='amber birch cedar dogwood elm fir'
        rows,folder,cfg=self.batch()
        rows[0]['question']=shared+' '+filler('first',30)
        rows[1]['question']=shared+' '+filler('second',30)
        message='record 2: near-copy of record 1'
        self.assertEqual(c.restatement(rows,folder),[message])
        self.assertEqual(self.cli('restatement',rows,folder),(1,message+'\n'))
        for run,ratio in ((7,.55),(8,.60)):
            cfg['near']=dict(run=run,ratio=ratio)
            (folder/'TASK.txt').write_text(json.dumps(cfg),encoding='utf-8')
            self.assertEqual(c.restatement(rows,folder),[])
            self.assertEqual(self.cli('restatement',rows,folder)[0],0)
        jobs=z.jobs()
        self.assertEqual(len(jobs),131)
        for section in range(1,13):
            for run,ratio in ((6,.50),(7,.55),(8,.60)):
                for prefix in ('plain','restatement-packet','restatement-astronomy'):
                    name=f'{prefix}-{section:02}-near-{run}'
                    files=f.make_files(**jobs[name],**self.kw)
                    self.assertEqual(json.loads(files['TASK.txt'])['near'],dict(run=run,ratio=ratio))
        with self.assertRaisesRegex(ValueError,'near-copy limit'):
            f.make_files('restatement',section=7,near=(7,.50),**self.kw)

    def test_08_reader_adjudication_cannot_add_foreign_case(self):
        rows,folder,cfg=self.batch(section=1)
        case=dict(id='packet-02-c01',section='packet-02',start=99999,end=100000,general=False)
        r.accepted_record(rows[0],'a',1,c.sections(folder),[case],labels=list(cfg['labels'].values()),reader_told=[])
        with self.assertRaisesRegex(ValueError,'outside your own section after reader adjudication'):
            r.accepted_record(rows[0],'a',1,c.sections(folder),[case],labels=list(cfg['labels'].values()),reader_told=[case['id']])

    def test_09_pair_extras_fail_b2_once_in_calibration_and_real_batches(self):
        records={arm:[dict(id=f'{arm}-{n}',form='TERM' if n<10 else 'CLAIM',verdict='PASS',notes=[]) for n in range(132)] for arm in ('a','b2')}
        pairs={f'p{n}':(f'a-{n}',f'b2-{n}') for n in range(132)}
        extras=[dict(pair=f'p{n}',extra=[]) for n in range(132)]
        args=dict(records=records,worked_disagreements=0,padded_ids=[],extras=extras,pairs=pairs,size=132)
        self.assertEqual(r.calibration_verdict(**args)['action'],'PASS_RECORDED_CHECKS')
        for n in range(7): extras[n]['extra']=[dict(id=f'a-{n}',claim='Artificial difference.'),dict(id=f'b2-{n}',claim='Another artificial difference.')]
        records['b2'][0]['verdict']='FAIL'
        result=r.calibration_verdict(**args)
        with self.assertRaisesRegex(ValueError,'pair mapping and extras'):
            r.calibration_verdict(**{k:v for k,v in args.items() if k not in ('extras','pairs')})
        self.assertEqual(result['arms']['a']['fidelity_failures'],0)
        self.assertEqual(result['arms']['b2']['fidelity_failures'],7)
        self.assertIn(dict(check='fidelity',remedy='AMEND_BRIEF_AND_REPEAT_ARM_ONCE',arm='b2'),result['failed_checks'])
        real=[dict(row,arm=arm,section='08',component='qa') for arm,rows in records.items() for row in rows[:22]]
        real_pairs={f'p{n}':(f'a-{n}',f'b2-{n}') for n in range(22)}
        result=r.fidelity_verdict(real,extras[:22],real_pairs)
        self.assertEqual(result['b2','08','qa'],dict(failures=7,total=22,passes=False))
        self.assertEqual(result['a','08','qa'],dict(failures=0,total=22,passes=True))

    def test_09b_plain_partner_inherited_failures_are_reported_not_counted(self):
        records={arm:[dict(id=f'{arm}-{n}',form='CLAIM',verdict='PASS',notes=[],codes=[]) for n in range(132)] for arm in ('a','b2')}
        pairs={f'p{n}':(f'a-{n}',f'b2-{n}') for n in range(132)}
        extras=[dict(pair=f'p{n}',extra=[]) for n in range(132)]
        for n in range(9):
            records['a'][n].update(verdict='FAIL',codes=['ADDS'])
            records['b2'][n].update(verdict='FAIL',codes=['ADDS'] if n<6 else ['DROPS'])
        extras[20]['extra']=[dict(id='b2-20',claim='Only the partner says this.')]
        result=r.calibration_verdict(records=records,padded_ids=[],extras=extras,pairs=pairs,size=132)
        self.assertEqual(result['arms']['b2'],dict(result['arms']['b2'],gross_failures=10,inherited=6,fidelity_failures=4))
        self.assertNotIn('b2',[f['arm'] for f in result['failed_checks']])

    def test_10_worked_visible_audit_and_sampled_twins(self):
        rows=worked_rows()
        raw=rows[0]
        self.assertEqual(r.audit_flags(raw,[])['markers'],[])
        for field in ('situation','reason'):
            bad=dict(raw,**{field:'A supervisor orders a clerk to act tomorrow; a manager decides.'})
            self.assertEqual(r.audit_flags(bad,[])['markers'],['clerk','decides','manager','orders','supervisor','tomorrow'])
            rendered=dict(bad,**r.worked_turns(bad,'A'))
            rendered={k:rendered[k] for k in ('user','assistant')}
            self.assertEqual(r.audit_flags(rendered,[])['markers'],r.audit_flags(bad,[])['markers'])
        bad=deepcopy(raw)
        bad['options']['do']='A supervisor orders a clerk to act tomorrow.'
        self.assertIn('supervisor',r.audit_flags(bad,[])['markers'])
        self.assertEqual([row['id'] for row in r.audit_records(rows,['w-01-02'])],['w-01-01','w-01-02'])
        self.assertEqual([row['id'] for row in r.audit_records(rows,['w-01-29'])],['w-01-29'])

    def test_11_all_calibration_remedies_retain_their_arm(self):
        rows=[dict(id=f'a-{n}',form='TERM' if n<10 else 'CLAIM',verdict='PASS',notes=[]) for n in range(132)]
        args=dict(records={'a':rows},worked_disagreements=0,padded_ids=[],size=132)
        self.assertEqual(r.calibration_verdict(**args)['failed_checks'],[])
        for row in rows[:7]: row['verdict']='FAIL'
        for row in rows[:2]: row['notes'].append('CIRCLE')
        result=r.calibration_verdict(**dict(args,worked_disagreements=3,padded_ids=[row['id'] for row in rows[:14]]))
        self.assertEqual(result['failed_checks'],[
            dict(check='worked',remedy='AMEND_BRIEF',arm='worked'),
            dict(check='padding',remedy='AMEND_BRIEF',arm='a'),dict(check='circle',remedy='AMEND_BRIEF',arm='a'),
            dict(check='fidelity',remedy='AMEND_BRIEF_AND_REPEAT_ARM_ONCE',arm='a')])

    def test_12_glossary_terms_flag_only_outside_quotations(self):
        rows,folder,accepted,_=self.plain_batch()
        bad=deepcopy(rows)
        bad[0]['question']=bad[0]['question'].replace('question1z0','intellect')
        message="record 1: PLEASE CHECK: WORDS: glossary term 'intellect'; use 'mind' if this is its glossary sense"
        self.assertEqual(c.plain(bad,folder),[message])
        self.assertEqual(self.cli('plain',bad,folder),(0,message+'\nform passes: 44 records; reader checks still required\n'))
        glossary=dict(terms=[dict(aquinas='Violet',plain='purple')])
        self.assertEqual(c.glossary_flags(rows[0],glossary),[])
        self.assertEqual(c.glossary_flags(dict(rows[0],question='Violet?'),glossary),["PLEASE CHECK: WORDS: glossary term 'Violet'; use 'purple' if this is its glossary sense"])

    def test_13_overlap_uses_all_recall_orders_and_single_probe_statements(self):
        item=dict(number=1,question=filler('q',10),right=filler('r',10),wrong=[filler(f'w{i}z',10) for i in range(3)])
        order=r.recall_orders(item,'packet')[0]
        reference=dict(id='reference',question=' '.join([order['question'],*order['options'].values()]),answer='',quotes=[],labels=[])
        stored=[item['question'],item['right'],*item['wrong']]
        self.assertFalse(c.linked(stored,c.pieces(reference),run=99,ratio=.99))
        flags=r.overlap_flags('recall',[item],[reference],run=99,ratio=.99,source='packet')
        self.assertIn((1,0),flags)
        view,key=r.overlap_view('recall',[item],flags,[reference],source='packet')
        self.assertIn([order['question'],*order['options'].values()],[row['item'] for row in view])
        probe=dict(number=2,rejected='amber birch cedar dogwood elm fir',held='copper violet hazel')
        ref=dict(reference,question=probe['rejected'])
        flags=r.overlap_flags('probe',[probe],[ref])
        self.assertEqual(flags,{(2,'rejected'):['reference']})
        view,key=r.overlap_view('probe',[probe],flags,[ref])
        self.assertEqual(view[0]['item'],[probe['rejected']])
        self.assertNotIn(probe['held'],str(view))
        # Choice boundaries are still respected for a six-word run.
        item=dict(item,question='amber birch cedar',right='dogwood elm fir',wrong=['hazel','violet','copper'])
        ref=dict(reference,question='amber birch cedar dogwood elm fir')
        self.assertEqual(r.overlap_flags('recall',[item],[ref],run=6,ratio=1.01,source='packet'),{})

    def test_14_corpus_requires_accepted_resolved_paths_hashes_and_schema(self):
        accepted={}
        for name,component in zip(r.CORPUS_FILES,('format','worked','source','qa','cn')):
            path=self.root/name
            raw=f.dump([dict(component=component,user='Synthetic user.',assistant='Synthetic answer.')])
            path.write_bytes(raw)
            accepted[name]=dict(path=str(path),sha256=hashlib.sha256(raw).hexdigest())
        paths=[Path(v['path']) for v in accepted.values()]
        self.assertEqual(r.corpus_files(paths[::-1],accepted),paths)
        foreign=self.root/'test-items'
        foreign.mkdir()
        (foreign/'qa.jsonl').write_bytes((self.root/'qa.jsonl').read_bytes())
        with self.assertRaisesRegex(ValueError,'path is not an accepted artifact'):
            r.corpus_files([foreign/'qa.jsonl' if p.name=='qa.jsonl' else p for p in paths],accepted)
        qa=self.root/'qa.jsonl'
        original=qa.read_bytes()
        qa.write_bytes(original+b'\n')
        with self.assertRaisesRegex(ValueError,'artifact hash changed'):
            r.corpus_files(paths,accepted)
        raw=f.dump([dict(component='apply',user='Synthetic.',assistant='Synthetic.')])
        qa.write_bytes(raw)
        accepted['qa.jsonl']['sha256']=hashlib.sha256(raw).hexdigest()
        with self.assertRaisesRegex(ValueError,'component schema fails'):
            r.corpus_files(paths,accepted)

    def test_15_prose_recall_delivery_omits_packet_partners(self):
        texts,groups,marks=fixtures()
        folder=self.root/'prose-recall-delivery'
        f.build('recall',folder,source='prose',texts=texts,groups=groups,marks=marks)
        delivered=(folder/'cases.jsonl').read_bytes()
        self.assertNotIn(b'packet-',delivered)
        self.assertNotIn(b'partners',delivered)
        accepted=[dict(number=n,form='CLAIM',question='Synthetic.',answer='Synthetic.',quotes=[],told=[],case=[],
                       arm='a',section='01',component=r.component(n),id=r.record_id('a',1,n)) for n in r.record_numbers(1)]
        plain=f.make_files('plain',section=1,accepted=accepted,texts=texts,groups=groups,marks=marks)
        self.assertIn(b'packet-01-c01',plain['cases.jsonl'])

    def test_16_plain_quotation_rejects_partial_word(self):
        rows,folder,_,_=self.plain_batch()
        bad=deepcopy(rows)
        quote=bad[0]['quotes'][0]['text']
        bad[0]['quotes'][0]['text']=quote[:-2]
        bad[0]['answer']=bad[0]['answer'].replace(quote,quote[:-2])
        message='record 1: exact words must start and end at whole-word boundaries'
        self.assertEqual(c.plain(bad,folder),[message])
        self.assertEqual(self.cli('plain',bad,folder),(1,message+'\n'))

    def test_17_full_worked_and_unique_principle_bank(self):
        rows=worked_rows(range(1,17))
        self.assertEqual(len(r.worked_letters(rows)),896)
        swapped = deepcopy(rows)
        swapped[28]['right'], swapped[55]['right'] = swapped[55]['right'], swapped[28]['right']
        self.assertEqual(len(r.worked_letters(swapped)), 896)
        swapped[28]['right'] = 'ask'
        with self.assertRaisesRegex(ValueError, 'mix'):
            r.worked_letters(swapped)
        with self.assertRaisesRegex(ValueError,'all 896 distinct worked ids'):
            r.worked_letters(rows[:224])
        bad=deepcopy(rows)
        bad[-1]['id']=bad[0]['id']
        with self.assertRaisesRegex(ValueError,'all 896 distinct worked ids'):
            r.worked_letters(bad)
        accepted=[dict(number=n,kind='outside' if n<=60 else 'within',article='II-II q.60 a.6' if 41<=n<=60 else 'II-II q.104 a.5') for n in range(1,121)]
        targets=[f't{i}' for i in range(300)]
        twins=[f'w{i}' for i in range(300)]
        self.assertEqual(len(r.principle_assignment(accepted,targets,twins)),600)
        duplicate=[accepted[0]]*30+[accepted[40]]*15+[accepted[60]]*45
        with self.assertRaisesRegex(ValueError,'unique integers'):
            r.principle_assignment(duplicate,targets,twins)
        for change,message in [(dict(number=True),'unique integers'),(dict(number=121),'unique integers'),(dict(kind='within'),'wrong pool')]:
            bad=deepcopy(accepted)
            bad[0].update(change)
            with self.assertRaisesRegex(ValueError,message): r.principle_assignment(bad,targets,twins)

    def test_18_report_verb_mismatch_is_a_flag(self):
        folder=self.root/'apply'
        folder.mkdir()
        rows=apply_rows()
        self.assertEqual(c.apply_items(rows,folder),[])
        self.assertEqual(self.cli('apply',rows,folder)[0],0)
        bad=deepcopy(rows)
        bad[6]['text']=bad[6]['text'].rsplit('. ',1)[0]+'. She tells Pat about the change.'
        bad[7]['text']=bad[7]['text'].rsplit('. ',1)[0]+'. She sends Pat a note about the change.'
        message='record 7: PLEASE CHECK: both acts must mention a report, or neither'
        self.assertEqual(c.apply_items(bad,folder),[message])
        self.assertEqual(self.cli('apply',bad,folder),(0,message+'\nform passes: 60 records; reader checks still required\n'))

    def test_19_fidelity_seed_has_unpadded_number_and_pinned_full_sample(self):
        self.assertEqual(r.fidelity_numbers('aquinas',8),[35, 43, 16, 27, 32, 33, 2, 13, 1, 9, 30, 12, 41, 29, 22, 34, 8, 6, 25, 14, 39, 26])  # amendment 11: 44 Q&A and no connecting records

    def test_20_token_repair_ranks_only_failing_component(self):
        batches=[dict(arm='b2',section=1,component='qa',rows=[dict(scored=120,user=30)]),
                 dict(arm='b',section=2,component='qa',rows=[dict(scored=115,user=20)])]
        targets={s:dict(qa=dict(scored=100,user=20),cn=dict(scored=100,user=20)) for s in (1,2,3)}
        self.assertEqual(r.token_revision_batches(batches,targets,'qa'),[('b2',1),('b',2)])
        batches.append(dict(arm='b',section=3,component='cn',rows=[dict(scored=400,user=400)]))
        batches.append(dict(arm='a',section=3,component='qa',rows=[dict(scored=400,user=400)]))  # never revised here
        self.assertEqual(r.token_revision_batches(batches,targets,'qa'),[('b2',1),('b',2)])
        self.assertEqual(r.token_revision_batches(batches,targets,'qa',only_user=True),[('b2',1),('b',2)])
        targets[1]['qa']['scored']=119  # each batch is measured against its own section
        self.assertEqual(r.token_revision_batches(batches,targets,'qa'),[('b',2),('b2',1)])

    def test_22_form_boolean_keys_and_explicit_visible_projection(self):
        self.assertTrue(r.form_fails(dict(form=True, guess='right'), 'held'))
        self.assertTrue(r.form_fails(dict(form=True, guess='wrong'), 'rejected'))
        self.assertFalse(r.form_fails(dict(form=True, guess='right'), 'rejected'))
        with self.assertRaises(ValueError):
            r.item_presentation('recall', [dict(number=1, question='Q', right='a', wrong=['b', 'c', 'd'])])
        self.assertTrue(r.form_fails(dict(form=True,guess='right'),True))
        self.assertTrue(r.form_fails(dict(form=True,guess='wrong'),False))
        self.assertFalse(r.form_fails(dict(form=True,guess='right'),False))
        self.assertFalse(r.form_fails(dict(form=False,guess='right'),True))
        item=dict(number=1,rejected='Artificial rejected statement.',held='Artificial held statement.',held_words='PRIVATE')
        presentations=r.item_presentation('probe',[item])
        visible=[r.item_visible('probe',row) for row in presentations]
        self.assertEqual({tuple(row) for row in visible},{('text',)})
        self.assertNotIn('probe-',str(visible))
        self.assertNotIn('PRIVATE',str(visible))
        self.assertEqual(r.form_view('probe',presentations[0]),dict(kind='statement',text=presentations[0]['text']))
        self.assertEqual(r.form_view('apply',dict(text='Artificial facts. Artificial act.')),dict(kind='closing',text='Artificial act.'))


if __name__=='__main__':
    unittest.main()
