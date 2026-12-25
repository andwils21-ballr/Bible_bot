# The spot check

A blind re-render of one finished chapter, drawn at random, by a fresh session,
compared with the committed one (Andrew, 2026-12-24: every chapter is now
rendered, so there is no latest cycle to test). It looks for two things:

- **drift**: the slow slide away from the rules that a long-running session
  cannot see in itself;
- **phrases that might make a reader stumble**, on either side.

The first one was done by
hand on 2026-10-03 (1 Chronicles 14–17); it found notes saying a word was
"fixed as" something, wording copied from a parallel passage, and a broken
sentence filled in, and it found mistakes of its own.

A spot check reports; it does not change chapters while it runs. Afterward
(Andrew, 2026-10-12) Bible 2 fixes the rule breaks and the departures from the
Hebrew it found, logs them in the book's `PASTE/changes/` file, and adds the
choices of meaning to the book's `PASTE/renders/` file. Only the choices of
meaning go to Andrew.

The Routine "Bible_bot — weekly spot check (in Bible 2)" pings the Bible 2
session every Sunday at 3:10 PM Central (Andrew did not want a new session on
his dashboard every week). Bible 2 has seen the work, so it is not blind; the
rendering goes to a **fresh helper agent** (the Agent tool), which starts with
no memory and sees only the brief below. Bible 2 then does the comparison,
which needs no blindness. Any session that takes this over works the same way.


## The steps

1. Sync the repo (`git pull --rebase origin main`). Draw one chapter at random
   (`shuf -n 1`) from those with `tier: source` and at least 15 verses, leaving
   out Genesis and Exodus (closed), the fixed model Leviticus 17, and chapters
   already in `PASTE/spot-checks/`.
2. Make a copy without it and without its history: `git archive HEAD | tar -x -C
   <scratch>/spot`, then delete there the chapter's file, `docs/`, `COUNCIL.md`,
   `NOTES_FOR_ANDREW.md`, `SPEC_TALLY.md`, `archive/` and everything in `PASTE/`.
3. Give the rendering to a fresh helper agent, **on Opus** (pass the model
   explicitly, so a changed default can never put it on a smaller model),
   with **only** this brief, filled in, and nothing about the committed
   chapter:

   > You are rendering chapters for the Bible_bot project in `<scratch>/spot`.
   > Work only in that folder. Read CLAUDE.md, RENDERING_SPEC.md and the fixed
   > models in full, then render <Book> <chapter> (its file is missing) exactly as
   > ROUTINE_PROMPT.md steps 1–6 say (print the source first, readability pass,
   > `python3 check_chapters.py <files>`), writing the chapter file and a
   > judgment-call table. Open no copy of the project outside it. Do not commit, push, or look at git
   > history. Reply with the list of files written and your choices for Andrew.

4. Compare the helper's chapters with the committed ones, verse by verse and
   note by note. Run `python3 check_chapters.py` on both sets. Sort what
   differs:
   - **Rule breaks**: the rule's words, and which side broke it.
   - **Phrases a reader would stumble on** in the committed chapter: read every
     sentence as someone hearing it today (readability items 2, 5, 7 and 8).
   - **Translation differences**: where the meaning differs, with the Hebrew or
     Greek, and which one the source supports.
   - **Notes**: connections one side found and the other missed; notes that
     break the notes rules.
   - **The helper's own mistakes**, as plainly as the others.
   Leave out differences of wording that change nothing.
5. Write the report to `PASTE/spot-checks/<YYYY-MM-DD>.md`, under the header
   line `# Spot Checks`, and add one line to `NOTES_FOR_ANDREW.md` pointing to
   it. Times in Central. Commit only those two files
   (`Spot check <Book> <chapter>`), then
   `git pull --rebase origin main && git push origin main`. Remove the scratch
   copy.
6. Tell Andrew in three or four lines: the chapter checked, the rule breaks on
   each side, the phrases smoothed, and the one finding that matters most.

Never change a chapter, the spec, CLAUDE.md or any script in a spot check.

## Weekly source check (Andrew, 2026-11-16; weekly since 2026-12-17)

Every Sunday at 8:55 AM Central, Bible 2 checks every `Render` commit of the
past week (council item 104). Bible 2 does no original rendering; only
Bible Main renders.

1. For each new chapter, print the source (`python3 source_text.py <slug>
   <chapter>`) and read the English beside it, verse by verse.
2. Look for: words dropped or added; a reading the edition does not print, with
   no witness named; English that says something the source does not; a note
   that misquotes a source or this project's English; checker ERRORs.
3. Fix those in the chapter, log each in the book's `PASTE/changes/` file
   (`Where | Before | After`), and add any choice of meaning to the book's
   `PASTE/renders/` file. Words kept the same or not go to the council.
   Count each fix in `SPEC_TALLY.md` under the spec part it enforces; do the
   same for a spot check's fixes and for Andrew's requests.
4. `python3 check_chapters.py`, `python3 build_site.py && python3 progress.py`,
   commit `Source check <Book> <chapters>`, pull --rebase, push.
5. No message to Andrew unless something needs him.
