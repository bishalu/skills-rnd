---
name: frontend-iteration
description: Iterates on a UI element until it looks right — a short scored rubric, a screenshot every pass, fix the worst row, re-grade everything. Use for feature-scope front-end work that fits in one sitting: a control, an indicator, a panel, a set of marks, a motion pass, a colour or spacing fix, or any "make this look good" ask. Prefer over graded-iteration whenever the work fits in one sitting; escalate to it when the work outlives a session, stops being visual, or starts drifting.
---

# Frontend Iteration

Score it, look at it, fix the worst thing, look again. Stop when every row is an A.

## Setup — two lines, not two files

**Write the ask back as 2–3 components, in the user's own words**, and check each has a row.
Paraphrasing into your own words is how it quietly becomes a different job.

Then name the roster: which craft skill owns each likely problem (see Craft).

No lighthouse file, no weights, no scripts. At six rows on one screen the priority order is a glance.

## The loop

1. **Name 3–6 aspects**, specific to this element. In the response, not a file.
2. **Screenshot and grade every aspect A–F before changing anything.** That is the baseline.
3. **Mark the one row that must not regress** — the constraint. Legibility, contrast, a hit target.
   Without it, a cosmetic row can legitimately win "fix the lowest" and cost you the thing that mattered.
4. **Fix the lowest. One aspect per pass.**
5. **Re-screenshot and re-grade every row**, including the ones you didn't touch.

6. **Every time you re-grade, grade the rubric too.** The rows were written
   before you had seen the thing working, so they are the least-tested artifact
   in the run — and scope expands as you get into the detail, which is exactly
   when a rubric silently becomes a different job's rubric.

Repeat from 4. Stop when every row is an A, then show the before/after grades.

## Grading the rubric — every re-grade, and it is not optional

A rubric is a guess made at the moment you understood the problem least. It goes
stale in four specific ways, and each has a fix:

- **A fault appeared in a screenshot that no row covers.** That gap IS the new
  row. Add it and grade it from this pass, not from the baseline.
- **A row has read A since the baseline.** It is protecting something rather than
  measuring it. Either sharpen it until it can fail, or retire it and say why.
- **A row cannot be measured honestly** — it reads pixels off a canvas, or a
  state the run never reaches. Retire it. A row that cannot fail is not a row.
- **A row measures the wrong quantity.** The classic: it grades what was built
  rather than what the visitor sees. Rewrite the row, then re-grade every pass
  it has ever passed, because those grades were about something else.

Also check the constraint. It was chosen before you knew where the risk actually
was, and the real one is often a row you added later.

### And keep it tethered — the rubric may grow, the job may not

**Write the phase's goal in one sentence at the top of the rubric, and leave it
there.** Every rubric grading re-reads it. A new row is only allowed if it serves
that sentence.

Digging into detail surfaces real problems that are not this phase's problem —
a slow query, a retrieval that misses, a whole surface nobody scoped. Those are
findings, and they are worth more than the row you were about to write. But
folding one into the current rubric silently swaps the job, and the swap always
looks like diligence at the time.

So when a finding does not serve the sentence: **park it, name it, and say what
it would cost.** It becomes the next phase or a line in the report. It does not
become a row here.

The test is one question: *if I fix this, have I finished what this phase set out
to do — or have I finished something else?*

**Say what changed and why, in the report.** A rubric that never changed during a
run was not being used — the same way a first pass with nothing below B means it
was too kind.

**And if a row has not moved in three passes, that is the rubric's finding, not
the element's.** Either the fixes are at the wrong altitude or the row is
measuring something you cannot move from here. Say which.

**B is not done.** A B is a row you found the problem in and stopped short of fixing — the most
common place for one to sit is a fault you have decided belongs to somebody else's phase. Either
fix it or say plainly why it cannot be fixed here; "good enough" is not a grade.

## IMPORTANT: grade from the image, every pass

This is the one rule worth stating twice, because skipping it is the only way the method fails
silently. A row graded from the diff, from the CSS, or from what you changed last pass is not
graded. Carrying a grade forward because "I didn't touch that" is exactly what hides regressions —
the fix you just made is what changed it.

Crop tight and shoot at 3–5× device scale. These are few-pixel marks; at 1× the thing being judged
is smaller than the judgement. **Name the image file in the report** — evidence, not assertion.

If you cannot see it, grade it `?` and say why. Never `A`.

> **The crop outranks the number.** When a measurement passes and the screenshot looks wrong, the
> screenshot is right and the rubric is missing a row. Add it.

## Grade for the person who will actually use it, not for you

The single most common way a rubric passes on a broken thing: every row was
written by someone with good eyes, a fast machine, a large screen and a mouse,
grading for someone who has none of those.

**Name the real user in the setup line, and put their constraints in as rows.**
"Much of this audience is over sixty and on a phone" is not colour — it is three
rows you now owe:

- **Tap targets ≥ 44×44px, measured on the rendered element.** WCAG 2.5.5 is the
  floor, not the goal. Controls ship at 31px because 31px looks right on a
  desktop to somebody who is not the user. Measure every interactive element in
  the state it is actually used in, and list the ones that fail with their size.
- **Body and control text ≥ 14px, at ≥ 4.5:1 where it actually sits.** Both
  halves matter: measure contrast against the real backdrop, not a swatch, and
  crop to the glyphs — a 44px control holding 14px of text is mostly background,
  and sampling the whole box reports the paper, not the ink.
- **A label means something without the backstory.** "more V" reads as a stray
  capital to anyone who has not read why V is there. Four more characters buys a
  label that stands alone.

Then the ones that are about the body rather than the eye: can it be done
one-handed, does anything require a drag or a long-press, does an error say what
to do next, and does the whole task still work with the keyboard alone.

**If a row cannot fail for your user but could fail for theirs, it is their
version of the row that belongs in the rubric.**

## Name the aspect so it can be graded

Vague axes cannot be graded and will read A forever.

| Instead of | Write |
|---|---|
| polish | holds contrast against both the fill and the video under it |
| looks clean | ink stays under ~12% at the densest real case |
| better hierarchy | the label is the second thing read, not the first |
| feels sleek | reads as one drawn object, not two strokes and a gap |

Aspects that repay attention: contrast *where it actually sits*, ink weight at density, crafted
object vs default rule, the extremes of real data, separation from whatever it overlaps, and
whether the element earns its space at all.

## Grade at the real data, at its worst

An invented fixture certifies things that fall apart in production. Find the real extremes — most
items, longest string, densest case, empty case — and grade there. Drawn over live content? Grade it
over the content, not over a convenient background.

Read the data before designing an encoding for it. A meter built on a distinction the real corpus
never makes reads empty on every row forever.

**A baseline with nothing below B means the rubric is too kind.** Go back and find what you're
protecting.

## Two traps specific to this work

- **A mask or a clip erases the layer you added.** If contrast comes from a shadow or an outline, it
  is painted outside the box and a mask on that element removes it entirely. Put the mask on an
  inner child, or get the contrast from something inside the box.
- **A sweep that runs on page load never sees a state that only exists after an action** — a panel
  that opens on click, a control that appears after a query. Drive to the state, then look.

And never loosen a check to get it green. If a measurement disagrees with what you see, one of them
is wrong and which one is the finding.

## Craft

**Always invoke `frontend-design:frontend-design` before the first fix.** Not only when a row looks
like a design problem — that judgement is made by the same eye that wrote the rubric, and it is
exactly the eye that will call a spacing fault a bug and skip the pass. Load it once at the top of
the run, then work the rows; it decides what good looks like here and this skill decides whether
you are there yet.

Then, when the lowest row is owned by a different craft, invoke that one too, take one pass,
re-grade:

| Lowest row is about | Invoke |
|---|---|
| reads templated · type · colour · motion · the signature | `frontend-design:frontend-design` |
| any user-visible words — label, empty state, error, heading | `technical-zen-writer` |
| a chart, meter, sparkline, legend, axis, colour-by-series | `dataviz`, before writing chart code |
| running or screenshotting the thing being graded | whatever project skill owns it |

**Never define good here.** This skill decides *whether it is there yet*; `frontend-design` decides
*what it should be*. Restating a compressed version of its guidance is how the two contradict
each other.

**The incumbent outranks a fresh choice.** The project's existing design system, tokens and motion
language win unless the row is specifically that they are wrong.

## Stopping

Stop when every row is an A. Also stop, and say so, when a row has not moved in three passes — that
is a finding about the rubric or the altitude of the fixes, not a reason to push harder.

**A `?` is not a stopping state either.** A row you could not see is the one most likely to be
hiding something, so before accepting it, ask what ELSE would be true if the thing worked — and
test that instead. A property you cannot observe directly is usually downstream of one you can:
you may not be able to simulate a phone's browser chrome, but you can resize the viewport to the
height that chrome would leave and assert nothing is clipped. Reach for the proxy before the
shrug.

## Reporting

End with the table, and the image you graded from:

```
aspect                                    before  after
contrast over the lime fill                 F       A
reads as one object, not two strokes        D       A
holds at 33 items                           C       A
```

Say which rows you never managed to see, and why — a row you could not verify is a finding, not a
rounding error. Show the grades and the result, not the deliberation.

## What this deliberately leaves out

No lighthouse file, no ranking script, no standing cron loops, no cold-reader subagent, no coverage
printer. Those are insurance against context loss and many-pass drift, neither of which has a
premium to earn inside one sitting — and cron loops fire only while the session is idle, which a
focused sitting is not.

**Escalate to `graded-iteration`** when the work spans more than one sitting or survives a
compaction; when the same correction has been needed twice; when what is being graded stops being
visual (a ranker, a matcher, latency, a migration); or when you need to prove direction has not
drifted, not just that the rows are green.
