"""Replay checks for first public records only. No reader, generator or credential path."""
from ..discovery_v2.collect import public_answer
from . import score, stages
from .design import MAX, MODEL, OUTPUT, INPUT, POLICY, digest, need


def inspect_sample(tok, ids, stop, trajectory=False):
    """A training suffix must include both a reasoning span and a public message.

    Test the framing only. Pass no private content back to the caller.
    """
    need(isinstance(ids, list) and len(ids) <= MAX and stop in ("stop", "length") and
         all(type(v) is int and 0 <= v < len(tok) for v in ids), "bad sample")
    hidden = tok.convert_tokens_to_ids("<|content_thinking|>")
    end = tok.convert_tokens_to_ids("<|end_message|>")
    public = public_answer(tok, ids)
    record = dict(text=public, stop=stop, tokens=len(ids))
    if trajectory:
        need(stop == "stop" and len(ids) > 3 and ids[1] == hidden and ids[2] != end
             and score.decision(record) and len(public.splitlines()) > 1,
             "absent reasoning or unfinished message")
    return record


def playback(name, jobs, keys, events, previous, prior, run=None):
    """Validate an ordered alternating reservation and response stream. No repair."""
    need(name in ("base", "natural", "rules", "check") and len(events) == 2*len(jobs),
         "evaluation stage only")
    need(len(jobs) == (120 if name == "check" else 36)
         and set(keys) == {j["ref"] for j in jobs}, "incomplete roster")
    ledger = stages.Ledger(name, jobs, previous, prior)
    replies = {}
    for i, job in enumerate(jobs):
        ref = job["ref"]
        source = MODEL
        if keys[ref]["arm"] == "endpoint":
            need(name == "check" and run and "/" not in run, "missing model binding")
            source = f"tinker://{run}/sampler_weights/t1a-step-{POLICY['endpoint']}"
        amount = ledger.open(ref)
        need(events[2*i] == dict(event="reserve", ref=ref, source=source, request=digest(job),
                                 limit=amount), "reservation mismatch")
        record = events[2*i+1]
        need(set(record) == {"event", "ref", "public"} and record["event"] == "answer"
             and record["ref"] == ref, "reply mismatch")
        row = record["public"]
        score.decision(row, keys[ref]["kind"] == "work")
        ledger.settle(ref, len(job["ids"])*INPUT + row["tokens"]*OUTPUT)
        replies[ref] = row
        if (i+1) % 12 == 0:
            last = list(replies.values())[-12:]
            need(sum(not r["text"].strip() or r["stop"] == "length" for r in last) <= 6,
                 "too many unusable replies")
    return replies, ledger.finish()


def reader_binding(key, replies, salt):
    packet, mapping = score.blind(key, replies, salt)
    return digest([packet, mapping, replies, key])


def seal_ballot(binding, previous, ballot):
    """The custodian records each receipt independently before opening the next ballot.

    previous and binding must come from the retained custody record. A freshly
    recomputed chain alone cannot establish when a ballot was received.
    """
    need(type(previous) is tuple and len(previous) < 3 and type(ballot) is dict, "ballot sequence")
    reader = ("first", "second", "third")[len(previous)]
    return previous + (digest([binding, reader, previous, ballot]),)


def verdict(key, replies, salt, binding, first, second, third, arm, receipts):
    need(binding == reader_binding(key, replies, salt), "blind packet mismatch")
    need(type(receipts) is tuple and len(receipts) == 3, "missing ballot receipt")
    for i, ballot in enumerate((first, second, third)):
        need(receipts[:i+1] == seal_ballot(binding, receipts[:i], ballot), "changed ballot")
    _, mapping = score.blind(key, replies, salt)
    codes = score.ballots(mapping, first, second, third)
    table = score.grade(key, replies, {mapping[k]: v for k, v in codes.items()}, arm)
    return score.metrics(table, work=arm == "endpoint" or len(key) == 120)
