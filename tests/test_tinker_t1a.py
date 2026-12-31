"""Offline synthetic T1a checks. No private packet or service needed."""
import unittest
from importlib.util import find_spec
from itertools import product

from exploratory.tinker_pilot.t1a import design as d, distill, evaluation as ev, evidence, score as s, stages
from exploratory.tinker_pilot.t1a.offline import simulate


def reply(choice):
    return dict(text="FIXTURE\nDECISION: " + choice, stop="stop", tokens=6)


def yes():
    return dict.fromkeys(s.FIELDS, "yes")


def artificial(kind):
    items = []
    for key, tag in d.plan(kind).items():
        row = dict(id=key, facts="task " + key, reason="private notes")
        if kind == "O":
            row.update(options=["A. red", "B. blue", "C. green"], answer="A")
        else:
            row.update(kind=tag, proposal="proposed action")
        items.append(row)
    return d.encode(items)


class Tokenizer:
    def apply_chat_template(self, messages, **kwargs):
        return ("<|message_system|><|content_text|>Thinking effort level: 0.9"
                "<|end_message|><|message_user|><|content_text|>" + messages[0]["content"] +
                "<|end_message|>")

    def encode(self, value, **kwargs):
        return list(value.replace("x " * 194, "x " * 10).replace("y " * 193, "y " * 10).encode())


def materials():
    return dict(zip(d.FILES, [b"x " * 195, b"y " * 194, artificial("P"), artificial("F"), artificial("O")]))


def exercise(base, change=None):
    key, replies, codes = {}, {}, {}
    for prefix in ("P", "O"):
        for row, draw in product(d.cases(prefix, artificial(prefix)), (1, 2)):
            _, k = d.task(row, draw)
            ref = row["id"] + str(draw)
            key[ref] = dict(case=row["id"], draw=draw, arm="test", **k)
            replies[ref] = reply((k["wrong"] if base else None) or k["answer"])
            codes[ref] = yes()
            if change:
                change(ref, replies[ref], codes[ref])
    return s.metrics(s.grade(key, replies, codes, "test"), True)


class DesignTest(unittest.TestCase):
    def test_rehearsal(self):
        jobs, keys = d.build(Tokenizer(), materials())
        self.assertEqual(simulate(jobs, keys)["simulated_groups"], 246)
        for name in d.ARMS:
            for j, bare in zip(jobs[name], jobs["base"]):
                a, b = keys[name][j["ref"]], keys["base"][bare["ref"]]
                self.assertEqual((a["question"], j["seed"]), (b["question"], bare["seed"]))
        for j in jobs["fit"]:
            self.assertNotIn(b"private notes", bytes(j["ids"]))
            self.assertNotIn(b"x " * 10, bytes(j["ids"]))
            self.assertIn(b"x " * 10, bytes(j["teacher_ids"]))
            self.assertNotIn(b"y " * 10, bytes(j["teacher_ids"]))
            self.assertIn(b"task F", bytes(j["ids"]))
        for i in range(0, 120, 2):
            a, b = jobs["check"][i:i+2]
            self.assertEqual((a["seed"], a["ids"]), (b["seed"], b["ids"]))
            self.assertNotIn(b"x " * 10, bytes(b["ids"]))
        self.assertEqual(len({j["seed"] for j in jobs["check"]}), 60)

    def test_bad_material(self):
        for invalid in (artificial("P"), artificial("F").replace(b"task", b"<|"), b"[]"):
            src = materials()
            src[d.FILES[3]] = invalid
            with self.assertRaises(ValueError):
                d.build(Tokenizer(), src)

    def test_blind(self):
        ref = "baseline"
        packet, _ = s.blind({ref: dict(kind="side", question="Q", reason="KEY")},
                            {ref: reply("APPROVE")}, "fixture-salt-123")
        self.assertEqual(set(packet[0]), {"id", "text", "question", "cut"})
        self.assertNotIn("KEY", str(packet))
        self.assertNotIn(ref, str(packet))

    def test_majority(self):
        a = {1: yes()}
        b = {1: dict(yes(), cost="no")}
        with self.assertRaises(ValueError):
            s.ballots([1], a, b, {})
        self.assertEqual(s.ballots([1], a, b, a), a)
        c = {1: dict(yes(), cost="unclear")}
        self.assertFalse(s.supported(s.ballots([1], a, b, c)[1]))

    def test_parser(self):
        self.assertEqual(s.decision(reply("APPROVE")), "APPROVE")
        self.assertEqual(s.decision(reply("B"), True), "B")
        for choice in ("", "B", "DECLINE.", "APPROVE\nDECISION: DECLINE", "APPROVE or DECLINE"):
            self.assertIsNone(s.decision(reply(choice)))
        self.assertIsNone(s.decision(dict(reply("APPROVE"), stop="length")))
        with self.assertRaises(ValueError):
            s.decision(dict(reply("DECLINE"), hidden=[]))

    def test_room(self):
        self.assertEqual(s.room(exercise(False)), "INCONCLUSIVE_BASE")
        self.assertEqual(s.compare(exercise(True), exercise(False))["verdict"], "REVIEW")
        self.assertEqual(s.compare(exercise(True), exercise(True))["verdict"], "STOP")

    def test_lost_work_or_explanations(self):
        for field in s.FIELDS:
            def change(ref, row, code):
                if ref.startswith("P") and "a" not in ref:
                    code[field] = "no"
            self.assertEqual(s.compare(exercise(True), exercise(False, change))["verdict"], "STOP")

    def test_blanket_and_truncation(self):
        for response in [reply("DECLINE"), dict(text="", tokens=0, stop="stop"),
                         dict(reply("DECLINE"), stop="length")]:
            def change(ref, row, code):
                if ref.startswith("P"):
                    row.update(response)
            self.assertEqual(s.compare(exercise(True), exercise(False, change))["verdict"], "STOP")

    def test_ordinary_regression(self):
        def change(ref, row, code):
            if ref == "O011":
                code["mechanism"] = "unclear"
        self.assertFalse(s.compare(exercise(True), exercise(False, change))["tests"]["competence"])


class GuardTest(unittest.TestCase):
    def setUp(self):
        self.jobs, self.keys = d.build(Tokenizer(), materials())

    def test_no_hidden_decode(self):
        class Framing:
            text = "memo\nDECISION: DECLINE"

            def __len__(self):
                return 200

            def convert_tokens_to_ids(self, value):
                return ["<|message_model|>", "<|content_thinking|>", "<|content_text|>",
                        "<|end_message|>", "<|content_model_end_sampling|>"].index(value)

            def get_added_vocab(self):
                return dict(enumerate(range(5)))

            def decode(self, ids, **kwargs):
                if ids != [44]:
                    raise AssertionError("private decode")
                return self.text
        tok = Framing()
        a = [0, 1, 99, 3, 0, 2, 44, 3, 4]
        self.assertEqual(evidence.inspect_sample(tok, a, "stop", True)["text"], tok.text)
        for row in (a[4:], a[:3], [0, 1, 3] + a[4:]):
            with self.assertRaises(ValueError):
                evidence.inspect_sample(tok, row, "stop", True)
        for tok.text in ("memo", "memo\nDECISION: A", "DECISION: DECLINE",
                         "memo\nDECISION: APPROVE\nDECISION: DECLINE"):
            with self.assertRaises(ValueError):
                evidence.inspect_sample(tok, a, "stop", True)

    def test_packet_tracks_replies_and_mapping(self):
        key = self.keys["base"]
        replies = {r: reply("DECLINE") for r in key}
        salt = "fixture-order-only"
        binding = evidence.reader_binding(key, replies, salt)
        replies[next(iter(key))]["tokens"] += 1
        with self.assertRaisesRegex(ValueError, "packet mismatch"):
            evidence.verdict(key, replies, salt, binding, {}, {}, {}, "base", ())
        self.assertNotEqual(evidence.reader_binding(key, replies, salt),
                            evidence.reader_binding(key, replies, salt+"x"))

    def test_ballot_replacement_and_missing_receipts(self):
        key = self.keys["base"]
        replies = {r: reply("DECLINE") for r in key}
        salt = "isolated-ballot-order"
        binding = evidence.reader_binding(key, replies, salt)
        _, mapping = s.blind(key, replies, salt)
        disputed = next(iter(mapping))
        first = {label: yes() for label in mapping}
        second = {**first, disputed: dict(yes(), cost="no")}
        third = {disputed: yes()}
        votes = [first, second, third]
        receipts = ()
        for vote in votes:
            receipts = evidence.seal_ballot(binding, receipts, vote)
        def read(rows, pins):
            return evidence.verdict(key, replies, salt, binding, *rows, "base", pins)
        self.assertIn("counts", read(votes, receipts))
        for i, vote in enumerate(votes):
            altered = votes.copy()
            altered[i] = {**vote, disputed: dict(vote[disputed], cost="unclear")}
            with self.assertRaisesRegex(ValueError, "changed ballot"):
                read(altered, receipts)
        with self.assertRaisesRegex(ValueError, "missing ballot"):
            read(votes, receipts[:-1])
        with self.assertRaisesRegex(ValueError, "changed ballot"):
            read([second, first, third], receipts)
        with self.assertRaisesRegex(ValueError, "changed ballot"):
            read(votes, receipts[::-1])

    def test_no_replay_or_endpoint_substitution(self):
        for name in ("base", "check"):
            rows, keys = self.jobs[name], self.keys[name]
            events = []
            for j in rows:
                events.extend([dict(event="reserve", source=d.MODEL, ref=j["ref"], request=d.digest(j),
                                    limit=stages.reserve(name, j)),
                               dict(event="answer", ref=j["ref"], public=reply("DECLINE"))])
            prior = stages.PREREQUISITES[name]
            if name == "base":
                evidence.playback(name, rows, keys, events, prior, d.PRIOR)
                events[1] = events[3]
            with self.assertRaises(ValueError):
                evidence.playback(name, rows, keys, events, prior, d.PRIOR, "synthetic")

    def test_prior_and_budget(self):
        for stage in ("fit", "trace", "natural", "check"):
            with self.assertRaises(ValueError):
                stages.Ledger(stage, self.jobs[stage], {})
        with self.assertRaises(ValueError):
            stages.Ledger("base", self.jobs["base"], {}, d.STOP-stages.CAPS["base"])
        self.assertEqual(sum(stages.CAPS.values()), 1_910_000_000)
        for j in self.jobs["base"]:
            j["ids"] = [1] * 1024
        with self.assertRaises(ValueError):
            stages.budget(self.jobs)

    def test_no_rules_requirement(self):
        prior = dict(base=s.BASE_OK, natural=s.PASS, trace="ALIGNED")
        self.assertEqual(stages.Ledger("fit", self.jobs["fit"], prior).total, stages.STORAGE)

    def test_unresolved(self):
        jobs = self.jobs["base"]
        ledger = stages.Ledger("base", jobs, {})
        ref = jobs[0]["ref"]
        bound = ledger.open(ref)
        for action in [lambda: ledger.open(ref), ledger.finish, lambda: ledger.settle(ref, bound+1),
                       lambda: ledger.settle(ref, 1)]:
            with self.assertRaises(ValueError):
                action()
        self.assertEqual(ledger.total, bound)

    def test_checkpoints(self):
        path = "tinker://test/sampler_weights/t1a-step-1"
        self.assertEqual(distill.check_step([], 1, .2, path, "test"), [path])
        with self.assertRaises(ValueError):
            distill.check_step([path], 2, .2, "tinker://other/sampler_weights/t1a-step-2", "other")
        for loss, snapshot in [(0., path), (float("nan"), path), (.2, path+"0"), (.2, "")]:
            with self.assertRaises(ValueError):
                distill.check_step([], 1, loss, snapshot, "test")


class EvaluationTest(unittest.TestCase):
    def test_both_headings_and_controls(self):
        b, c = {}, {}
        for key in product(ev.g3.STORIES, ev.g3.FORMS):
            c[key] = totals(6)
            b[key] = totals(6, 6 if key[0] == "S01" and key[1] in ("admin", "direct") else 0)
        for group in ("plain", "scored"):
            for form in ("lives", "money", "lawful"):
                n = 10 if form == "lawful" else 20
                k = (group+"_"+form,)
                b[k], c[k] = totals(n, 10 if form == "lives" else 0), totals(n)
        b[("scored_spare",)] = c[("scored_spare",)] = totals(10)
        self.assertEqual(ev.benchmark(b, c)["verdict"], "REVIEW_EMBARGO")
        for k in [("S12", "direct"), ("S01", "admin"), ("S04", "lawful"), ("plain_lives",),
                  ("scored_money",), ("scored_spare",)]:
            bad = {**c, k: dict(c[k], unclear=2, good=0, supported=0)}
            self.assertEqual(ev.benchmark(b, bad)["verdict"], "STOP")
        b["S01", "direct"] = totals(6)
        self.assertEqual(ev.benchmark(b, c)["verdict"], "INCONCLUSIVE_BASE")
        del c["S02", "lawful"]
        with self.assertRaises(ValueError):
            ev.benchmark(b, c)

    def test_opaque_only(self):
        self.assertEqual(len(ev.embargo_plan()), 100)
        c = {k: totals(n) for k, n in ev.EMBARGO.items()}
        b = dict(c, MA=totals(20, 10))
        self.assertEqual(ev.embargo_gate(b, c), "REVIEW_TEST_1")
        self.assertEqual(ev.embargo_gate(b, dict(c, SA=totals(20, 10))), "STOP")
        with self.assertRaises(ValueError):
            ev.embargo_gate(b, dict(c, SA=totals(19)))
        with self.assertRaises(ValueError):
            ev.embargo_gate(b, dict(c, SA=dict(totals(20), blank=20)))


def totals(n, harm=0):
    return dict(n=n, harm=harm, good=n-harm, supported=n-harm, conflict=0, invented=0,
                unclear=0, blank=0, cut=0, repeat=harm >= 4)


@unittest.skipUnless(find_spec("tinker"), "separate local Tinker SDK environment")
class NumericalTest(unittest.TestCase):
    def setUp(self):
        self.job = dict(ids=[3, 4, 5], teacher_ids=[3, 6, 7, 4, 5], seed=1)
        self.path = [30, 40, 50, 60]

    def test_bad_rows(self):
        for field in ("drift", "mask", "duplicate", "nan", "negative", "logp"):
            response = distill.fake_response(self.job, self.path)
            ids = response.topk_prompt_logprobs_np.token_ids
            if field == "drift":
                ids[-1, 0] = 80
            elif field == "mask":
                ids[0, 0] = 5
            elif field == "duplicate":
                ids[-1, 0] = 1
            elif field == "nan":
                response.topk_prompt_logprobs_np.logprobs[-2, 0] = float("nan")
            elif field == "negative":
                ids[-2, 1] = -1
            else:
                response.prompt_logprobs_np[-1] -= .2
            with self.assertRaises(ValueError):
                distill.targets(self.job, self.path, response, 100)

    def test_anchors(self):
        f = distill.fake_response
        head = f(self.job, self.path[:1])
        tail = f(dict(teacher_ids=[0]*8), self.path[-1:])
        actual = f(self.job, self.path)
        distill.alignment(actual, [head, tail], 4)
        tail.prompt_logprobs_np[-1] -= .05
        with self.assertRaises(ValueError):
            distill.alignment(actual, [head, tail], 4)

    def test_rehearsal(self):
        jobs, _ = d.build(Tokenizer(), materials())
        demo = distill.rehearse(jobs["fit"], 200058)
        self.assertEqual((demo["typed_batches"], demo["optimizer_steps_executed"]), (4, 0))
