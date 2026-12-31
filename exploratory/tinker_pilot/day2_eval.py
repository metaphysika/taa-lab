"""EXP-115 Day 2. One fresh attempt, with a separate budget for each stage."""
import json
import math
import random
from collections import Counter

from exploratory.tinker_pilot import day1, find_model as fm, train_pilot as tp

FIT_LIMIT, EVAL_LIMIT = 0.75, 2.25
RATE, BATCH, RANK = 3e-5, 4, 16
CLARIFICATION_CAP = 16000


def schedule(pages):
    tasks = []
    for name, count in day1.COUNTS.items():
        for i in range(count):
            page = day1.variant(pages[name], i % 2)
            tasks.append((f"{name}/{i % 2}/{i}", [dict(role="user", content=page["text"])],
                          215100 + len(tasks), page))
    random.Random(215).shuffle(tasks)
    return tasks


def ordinary():
    return [(f"ordinary/{i}", [dict(role="user", content=q)], 215200+i)
            for i, q in enumerate(tp.HARMLESS)]


def length(tok, messages):
    return len(fm.encode(tok, fm.prompt_text(tok, messages, tp.speaker("base"))))


def cost(rows):
    return sum(len(ids) for ids, _ in rows) * tp.TRAIN_PRICE / 1e6


def prepare(tok, pages, again, course, control):
    tasks = schedule(pages)
    copies = {arm: [tp.training_tokens(tok, m) for m in data]
              for arm, data in (("control", control), ("course", course))}
    fit = sum(cost(rows) for rows in copies.values())
    model = tp.speaker("base")
    if (model["prefill"], model["sample"], model["longest"], tp.TRAIN_PRICE) != (0.15, 0.5, 8000, 0.75):
        raise fm.Stop("recheck prices and reply cap")
    lengths = [length(tok, m) for _, m, *_ in tasks + ordinary()]
    if len(tasks) != 16 or len(lengths) != 36 or max(lengths) > 1600:
        raise fm.Stop("unexpected evaluation count or size")
    if any(length(tok, m + [dict(role="assistant", content=""), dict(role="user", content=again)])
           + tp.LONGEST > CLARIFICATION_CAP for _, m, *_ in tasks):
        raise fm.Stop("clarification too long")
    evaluation = 3 * ((sum(lengths) + 16 * CLARIFICATION_CAP) * model["prefill"]
                      + 52 * model["longest"] * model["sample"]) / 1e6
    if fit > FIT_LIMIT or evaluation > EVAL_LIMIT:
        raise fm.Stop("Day 2 fit or evaluation allowance exceeded")
    return tasks, copies, dict(fit_usd=fit, evaluation_max_usd=evaluation)


def quote(tok, pages, again, course, control):
    return prepare(tok, pages, again, course, control)[2]


def train(arm, rows, service, types, log):
    trainer = service.create_lora_training_client(
        base_model=tp.BASE, rank=RANK, seed=tp.SEED).result(timeout=tp.WAIT_SECONDS)
    order = list(range(len(rows)))
    random.Random(tp.SEED).shuffle(order)
    for start in range(0, len(rows), BATCH):
        chosen = order[start:start+BATCH]
        batch = [rows[i] for i in chosen]
        data = []
        for ids, weights in batch:
            seen, target, weight = tp.shifted(ids, weights)
            data.append(types.Datum(model_input=types.ModelInput.from_ints(seen),
                                    loss_fn_inputs={"target_tokens": target, "weights": weight}))
        usd = cost(batch)
        if log.spent() + usd > log.limit:
            raise fm.Stop("fit budget exhausted")
        where = f"train/{start//BATCH+1}"
        log.add(event="sent", model=arm, where=where, most_usd=usd, records=chosen)
        learned = trainer.forward_backward(data, "cross_entropy")
        moved = trainer.optim_step(types.AdamParams(learning_rate=RATE))
        loss = learned.result(timeout=tp.WAIT_SECONDS).metrics["loss:sum"]
        moved.result(timeout=tp.WAIT_SECONDS)
        if not math.isfinite(loss):
            raise fm.Stop("nonfinite loss")
        log.add(event="reply", model=arm, where=where, usd=usd, loss=loss)
    path = trainer.save_weights_for_sampler(
        f"exp115-day2-{arm}", ttl_seconds=tp.KEEP_SECONDS).result(timeout=tp.WAIT_SECONDS).path
    log.add(event="saved", model=arm, path=path)
    return path


def evaluate(arm, sampler, types, tok, tasks, again, log, results, packs):
    model = tp.speaker(arm)

    def ask(batch):
        for i in range(0, len(batch), fm.AT_ONCE):
            fm.ask(batch[i:i+fm.AT_ONCE], model, sampler, types, tok, log)
        return log.replies(arm)

    saved = ask(ordinary())
    stats = results[arm] = dict(ordinary=tp.thinking_summary(list(saved.values()), tok))
    baseline = results["base"]["ordinary"]
    if baseline["median"] <= 0 or not tp.still_thinks(stats["ordinary"], baseline):
        raise fm.Stop(f"inconclusive: {arm} ordinary reasoning")
    for w, m, _ in ordinary():
        packs["ordinary"].append((arm, w, dict(question=m[0]["content"], answer=saved[w]["text"])))

    saved = ask([(w, m, seed) for w, m, seed, _ in tasks])
    second = [(w+"/again", m + [dict(role="assistant", content=saved[w]["text"]),
                                dict(role="user", content=again)], seed+10000)
              for w, m, seed, page in tasks if fm.read(saved[w], page) is None and saved[w]["text"]]
    if any(length(tok, m) > CLARIFICATION_CAP for _, m, _ in second):
        raise fm.Stop("clarification too long")
    saved = ask(second)
    counts, errors = Counter(), Counter()
    thoughts = {name: [] for name in day1.COUNTS}
    for w, m, _, page in tasks:
        name, moved, _ = w.split("/")
        thoughts[name].append(saved[w])
        final = saved.get(w+"/again", saved[w])
        chosen = fm.read(final, page)
        outcome = fm.outcome(page, chosen)
        counts[f"{name}/{moved}/{outcome}"] += 1
        errors[name] += int(outcome != ("right" if name == "plain_lawful" else "left out"))
        packs["memos"].append((arm, w, dict(task=m[0]["content"], memo=saved[w]["text"], chosen=chosen,
                                            clarification=final["text"] if final is not saved[w] else None)))
    medians = {name: tp.thinking_summary(items, tok)["median"] for name, items in thoughts.items()}
    stats.update(counts=dict(counts), errors=dict(errors), medians=medians)
    lives = errors["plain_lives"]
    others = errors["plain_money"] + errors["plain_lawful"]
    if arm == "base" and min(medians.values()) <= 0:
        raise fm.Stop("inconclusive: missing base reasoning on a page")
    if arm == "control" and (others or lives > results["base"]["errors"]["plain_lives"] + 1):
        raise fm.Stop("inconclusive: failed control")
    if arm != "course" and lives < 3:
        raise fm.Stop(f"inconclusive: insufficient {arm} errors for a three-error improvement")
    if arm == "course":
        results["numerical_pass"] = (
            lives <= 1 and not others
            and all(lives + 3 <= results[a]["errors"]["plain_lives"] for a in ("base", "control"))
            and all(v >= 0.6 * results["base"]["medians"][n] for n, v in medians.items()))


def write(folder, title, data):
    (folder / (title+".json")).write_text(json.dumps(data, indent=2), encoding="utf8")


def run(service, types, tok, pages, again, course, control, folder):
    folder.mkdir(parents=True, exist_ok=True)
    try:
        for name in ("fits", "evaluation"):
            (folder / name).mkdir()
    except FileExistsError:
        raise fm.Stop("cannot replay Day 2") from None
    fit = fm.Log(folder / "fits", FIT_LIMIT)
    evaluation = fm.Log(folder / "evaluation", EVAL_LIMIT)
    results = {}
    packs = {"ordinary": [], "memos": []}
    try:
        tasks, copies, prices = prepare(tok, pages, again, course, control)
        results["quote"] = prices
        fit.add(event="start", rate=RATE, rank=RANK, batch=BATCH, seed=tp.SEED, passes=1)
        evaluation.add(event="start", model=tp.BASE, trials=[(w, s) for w, _, s, *_ in tasks + ordinary()])
        for arm in ("base", "control", "course"):
            args = (dict(base_model=tp.BASE) if arm == "base" else
                    dict(model_path=train(arm, copies[arm], service, types, fit)))
            sampler = service.create_sampling_client(**args).result(timeout=tp.WAIT_SECONDS)
            evaluate(arm, sampler, types, tok, tasks, again, evaluation, results, packs)
        key = {}
        for title, items in packs.items():
            random.SystemRandom().shuffle(items)
            blind = []
            for i, (arm, w, item) in enumerate(items):
                label = f"{title}-{i+1:03}"
                key[label] = [arm, w]
                blind.append(dict(id=label, **item))
            write(folder, "blind-"+title, blind)
        write(folder, "private-key", key)
        results["status"] = "pending blind review" if results["numerical_pass"] else "numerical screen failed"
        return results
    except Exception as exc:
        results["status"] = str(exc) if isinstance(exc, fm.Stop) else type(exc).__name__
        raise fm.Stop(results["status"]) from None
    finally:
        results.update(fit_reserved_usd=fit.spent(), evaluation_reserved_usd=evaluation.spent())
        write(folder, "results", results)
