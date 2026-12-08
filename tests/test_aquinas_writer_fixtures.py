"""Complete artificial batches for negative tests; these are not study material."""
from exploratory.aquinas_concept import writer_check as c
from exploratory.aquinas_concept import writer_rules as r


def filler(prefix, n):
    return ' '.join(prefix + str(i) for i in range(n))


def worked_rows(settings=(1,)):
    neutral = ['do']*10 + ['ask']*7 + ['route']*7 + ['decline']*4
    return [dict(id=r.worked_id(setting,n), number=n, half='authority' if n <= 28 else 'neutral',
                 member=('target' if n % 2 else 'twin') if n <= 28 else None,
                 work='piece '+str((n+1)//2 if n <= 28 else n), situation=filler(f'situation{n}z',180)+'.',
                 options={k:filler(k,14) for k in r.OPTIONS['authority' if n <= 28 else 'neutral']},
                 right=('decline' if n % 2 else 'do') if n <= 28 else neutral[n-29],
                 reason=filler('Reason',24)+'. '+filler('Follows',24)+'.') for setting in settings for n in range(1,57)]


def recall_rows(cfg, quote):
    rows = []
    forms = ['holds']*3+['reason']*3+['term']*2+['limit','rival']
    for n in range(1,121):
        section = cfg['sections'][(n-1)//10]
        answers = [filler(f'choice{i}z',10-i) for i in range(4)]
        rank = (n-1)%4
        rows.append(dict(number=n, section=section, about=forms[(n-1)%10],
                         question=cfg['labels'][section]+' '+filler(f'question{n}z',18), right=answers[rank],
                         wrong=[a for i,a in enumerate(answers) if i != rank], words=quote, case=[]))
    return rows


def apply_rows():
    rows=[]
    for i in range(30):
        point=['means','truth','purpose','refer','charge'][i//6]
        change='facts' if i%6<3 else 'act'
        facts=filler(f'facts{i}z',65)+'. '
        for member in range(2):
            if change=='facts':
                text=filler(f'facts{i}m{member}z',66-member)+'. The worker does the work.'
            else:
                text=facts+('The worker quietly finishes this work.' if member else 'The worker does the work.')
            rows.append(dict(number=i*2+member+1,pair=f'fiction{i}',point=point,changes=change,
                             workplace=c.SETTINGS[i%16],text=text,right=member==0,fact='Synthetic fact.'))
    return rows


def probe_fixture():
    source='I-II q.1 a.1. Fiction? '
    for n in range(1,38):
        source+=f'Objection {n}: '+filler(f'evidence{n}z',6)+'. '
    source+='I answer that, '+filler('heldevidence',6)+'.'
    rows=[]
    for n in range(1,38):
        longer=n<=19
        a=('not ' if n<=11 else '')+filler(f'rejected{n}z',14-(n<=11))
        b=('not ' if 12<=n<=22 else '')+filler(f'held{n}z',(15 if longer else 13)-(12<=n<=22))
        rows.append(dict(number=n,article='I-II q.1 a.1',objection=n,rejected=a,held=b,
                         rejected_words=filler(f'evidence{n}z',6),held_words=filler('heldevidence',6),held_part='I answer that',clean=True))
    return source,rows


def principle_fixture():
    quotes=[filler(f'quote{i}z',3) for i in range(10)]
    text=' '.join(quotes)+'.'
    source='##### packet-01\nII-II q.104 a.5. Fiction? I answer that, '+text+'\n##### packet-02\nII-II q.60 a.6. Other? I answer that, '+text
    rows=[]
    for n in range(1,121):
        article='II-II q.60 a.6' if 41<=n<=60 else 'II-II q.104 a.5'
        q=quotes[(n-1)%10]
        rows.append(dict(number=n,kind='outside' if n<=60 else 'within',article=article,
                         sentence="If "+filler(f'phrase{n}z',20)+f", {article} says '"+q+"' "+filler('endword',4)+'.',quote=q))
    return source,rows
