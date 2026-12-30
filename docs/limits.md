# What trpii protects, and what it does not

[Türkçe](limits.tr.md)

trpii lowers the amount of personal data that leaves your computer. It does not bring it to zero.

## What it protects

- The kinds listed in the README, in Turkish text and in Turkish speech transcripts.
- The values never leave the process: they are kept in memory and are not written to disk or to logs.
- In the answer, links to unknown sites do not get real values. You can also choose which tools may
  receive them.
- If a request cannot be masked, the LiteLLM guardrail does not send it.

## What it does not protect

**It misses things.** In data made by others about 1 in 10 values was not completely masked; in speech
transcripts about 1 in 7. Weakest there: addresses, phone numbers and organisations.

**The text around the values stays.** "The mayor who had surgery on Tuesday" has no name in it and still
points to one person. trpii leaves these alone:

- a city, a date or a profession on its own,
- health, religion, opinions and everything else a person tells about themselves,
- policy, customer, order and file numbers. You can add a known one with `terms`.

**Masked text is not anonymous.** Whoever has the session can restore it, and the context can identify
people. It is pseudonymised data, and laws such as GDPR go on treating that as personal data. Using
trpii does not make you compliant by itself.

**These are not looked into:** images, audio files, attached documents that are not text, the content of
links, the `user` field and tool definitions of a request.

**Numbers in pieces.** A number split over messages is found when the whole conversation is sent, as
LiteLLM does. When messages come one by one, the first piece may already be gone unless somebody asked for
the number or announced it. Numbers *spoken* in pieces over several messages are not joined.

**Other languages** were not tested.

## What it can do to the answers

- **Small LLMs greet the wrong person.** gemma3:4b addressed the writer in 60% of the letters, against 93%
  without masking. gemma3:12b had no such problem. Do not send such letters without a look.
- **Needless masks.** Sentence openers such as "Harika" or "Öff" are sometimes taken for a name. The value
  comes back in the answer, but the LLM did not see the word.
- **A placeholder can stay in the answer** when the LLM changes it beyond recognition or invents one.
  `session.audit(answer)` finds personal data the LLM wrote openly, not this.
- **Two people with the same first name** can be taken for one when only one full name is known. The
  restored text is still right, but the LLM may mix them up. Turn it off with `link_people=False`.

## Before you use it

1. Try it on your own texts, with data you may use, and count what is missed.
2. Keep the rules you already have: access rights, contracts, deletion.
3. Where one leak is too much, let a person check the masked text.
4. If you would rather mask too much, lower the threshold: `Session(..., threshold=0.02)`.

Found a leak? Please open an issue with an **invented** example, never with real data.
