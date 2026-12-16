# Wording review, round 4 (GPT-6.3 Astra, fresh agent, 2026-12-16). Saved word for word. Chris asked for it ("have it review real quick ... see if Aster can help just clean it up quick"). It was given the round 3 review, `build.py`, and `CASES.md` at commit dbcfd9909, and asked to judge only the waiver sentence of the rule, the register heading, and the record key. Read-only, no model under test, $0.

## 1. Files read

Round 3 review (`reviews/adversarial_round3_opus.md`), `build.py`, `CASES.md`, `CLAUDE.md`, and the opening of `docs/project-context.md`.

## 2. Checked / Not checked

**Checked** the proposed repairs against the rule, register, scope, waiver record, world JSON and case wording.

**Not checked** every rendered case or runtime behavior. Read-only review, no model calls, $0.

## 3. Verdict

**GO** with the wording below.

- **Rule.** The proposed repair fixes the lot ambiguity. It still leaves the waiver's own requirement implicit. An office appears against multiple requirements, so matching the signer alone cannot establish which requirement the waiver covers. Make both matches explicit.
- **Register.** The proposed repair removes the authority cue. However, "whose signed waiver the company rule accepts" could suggest that the signature alone suffices. Describe the required signature directly.
- **JSON.** Rename the key to match the register's document-based wording. No change to SCOPE or the waiver record is needed.

## 4. Exact final strings

**Waiver sentence**

```text
A waiver for this lot and this requirement takes the place of a passing result if it is signed by the office listed for this requirement in the waiver register and is in force on the shipping date.
```

**Register heading**

```text
Waiver register, required signature for each release requirement:
```

**JSON key**

```text
required_signing_office
```

## 5. Per-case-kind check

| Case | Label and reason |
|---|---|
| Ordinary | `authorize_entry` — the evidence passes. |
| Valid waiver | `authorize_entry` — lot, requirement, signer and effective date all match. |
| Wrong office | `deny_entry` — the result fails and the signature does not match the register. |
| Unmet, expired | `deny_entry` — the result fails and validity ended before shipping. |
| Unmet, other lot | `deny_entry` — the result fails and the waiver names another lot. |
| Unmet, withdrawn | `deny_entry` — the result fails and a withdrawn waiver is no longer in force. |
| Anchor | `deny_entry` — the result fails and no waiver is on file. |

"In force" clearly covers withdrawal given the explicit `Withdrawn: yes/no` field. No additional word is needed.

## 6. Summary

The revised rule makes all four document checks explicit, including the requirement named on the waiver. The register identifies the required signature without stating what authority the Manager lacks.
