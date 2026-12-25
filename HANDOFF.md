# Handoff

How a new Claude picks this project up if the driving session is gone. Nothing
lives in a model's memory; everything is in this repo.

**Andrew: give a fresh Claude Code session this repo and say "read CLAUDE.md,
then HANDOFF.md, and take over."** That is the whole recovery procedure.

## Where the state lives

| Question | Answer |
|---|---|
| The goals, your role, the rules | `CLAUDE.md` (read first, every time) |
| How to write a chapter | `RENDERING_SPEC.md` |
| What chapter is next? | `python3 progress.py` |
| The source text | `python3 source_text.py <slug> <chapter>` |
| Andrew's requests (checkmarks only; cleared when all are done) | `PASTE/edits.md` |
| Render reports (new chapters), one file per book | `PASTE/renders/` |
| Before/after of every change to finished chapters, one file per book | `PASTE/changes/` |
| Choices Andrew has ruled on, one file per book | `PASTE/decided/` |
| Questions the sessions settle among themselves | `COUNCIL.md` (read its Open section) |
| The Routine's prompt, word for word | `ROUTINE_PROMPT.md` |
| Known problems, findings for Andrew | `NOTES_FOR_ANDREW.md` |

## Taking over

1. Attach the repo: `add_repo` with owner `andwils21-ballr`, repo `Bible_bot`,
   access `push`. Clone where the tool says, then `register_repo_root`.
2. Read `CLAUDE.md`, then `RENDERING_SPEC.md`, in full.
3. Read the last three rendered chapters, and the Genesis 25 notes, for voice.
4. **Turn off the old Routine first**, or two sessions will render the same
   chapters: `list_triggers`, find "Bible_bot — render next chapters", and
   `update_trigger` it with `enabled: false` (or ask a session that can, such
   as Bible 2). Keep the old session; it can still be asked questions.
5. Do one render cycle by hand, then create the new Routine (below) from the
   new session, so it fires there.

## The Routine

- **Timing:** three runs a day, at 2:00 PM, 7:00 PM and 1:00 AM Central (Andrew, 2026-11-07),
  from one trigger named "Bible_bot — render next chapters":
  `CRON_TZ=America/Chicago 0 1,14,19 * * *` (`trig_01QqWNtXbKURJrtiNTK4wCWe`, created 11:00 AM CST 2026-11-07 by the new Main). The cron is written in Central
  time, so the runs do not move when daylight time ends. The prompt is in
  `ROUTINE_PROMPT.md`, word for word. Whoever changes the live Routine changes
  this line in the same sitting.
- **Binding:** it is self-bound, meaning it fires into the session that created
  it, which gives it that session's repo access and model.
- **To recreate it:** from the new Opus session, `create_trigger` with the
  name and cron above, the prompt in `ROUTINE_PROMPT.md`, and neither
  `create_new_session_on_fire` nor `persistent_session_id`. Only after the old
  one is turned off (step 4 above).
- **Other Routines:** the weekly spot check ("Bible_bot — weekly spot check
  (in Bible 2)", Sundays 3:10 PM Central) fires into Bible 2, not into Main;
  a new Main leaves it alone.
- **Do not test with `fire_trigger`.** It spawns a separate session and gives a
  misleading failure. Wait for a real scheduled firing.

## Drift, and what stops it

A long-running session slides away from the rules without noticing, because it
copies its own recent output. The shadow run of 2026-10-03 showed it: notes
saying a word was "fixed as" something, in every run since 1 Kings 13, and
wording copied from Samuel into Chronicles where the Hebrew differs. Rereading
CLAUDE.md does not stop this; the examples are fresher than the rules. Four
things do (Andrew, 2026-10-03):

1. **`check_chapters.py`** runs before every commit and checks what a program
   can check. A program does not drift.
2. **Fixed models** (spec, "Two kinds of example"): Genesis 25, Exodus 33 and
   Leviticus 17 hold the rules; the book's recent chapters only set its
   writer's style.
3. **The session-start hook** (`.claude/hooks/session-start.sh`) installs the
   Python packages and puts the three rules above in front of every new cloud
   session on this repo.
4. **The weekly spot check** (`SPOT_CHECK.md`): a fresh session re-renders one
   finished chapter, drawn at random, blind and reports the differences.

A fresh session taking over should keep all four running, and should keep chat
with Andrew apart from render work where it can.

## Hard-won technical facts

- **Hebrew and English chapter divisions differ.** We follow the English;
  `source_text.py` prints the Hebrew numbering. Known offsets:
  - Genesis 31:55 = Hebrew 32:1.
  - Exodus 8:1–4 = Hebrew 7:26–29.
  - Leviticus 6:1–7 = Hebrew 5:20–26, and Leviticus 6:8–30 = Hebrew 6:1–23.
  - Numbers 16:36–50 = Hebrew 17:1–15, and Numbers 17:1–13 = Hebrew 17:16–28.
    Swete's Greek follows the English here.
  - Numbers 25 has 18 verses: Hebrew 25:19 is English 26:1.
  - Numbers 29:40 = Hebrew 30:1, and Numbers 30:1–16 = Hebrew 30:2–17. Swete's
    Greek follows the Hebrew here.
  - 1 Chronicles 6:1–15 = Hebrew 5:27–41, and 1 Chronicles 6:16–81 = Hebrew
    6:1–66. `source_text.py 1-chronicles 6` prints only Hebrew 6, so Hebrew
    5:27–41 must be printed too.

  Count the verses per chapter in the Hebrew file before rendering.
- **Swete's Greek does not line up with the Hebrew.**
  - It is out of step at Genesis 35:21–22, Exodus 7/8, Exodus 21/22,
    Leviticus 7 (Hebrew 7:21 is Swete 7:11) and Numbers 13 (Greek 13:1 is
    Hebrew 12:16, so Hebrew 13:33 is Greek 13:34).
  - In Exodus 25–40 it is a shorter, reordered edition, so check what is
    actually at a Greek verse number before citing it.
- **Hebrew searches must allow final letter forms** (ך ם ן ף ץ) or they quietly
  return nothing. Check the vowel points, not just the consonants.
- **Letters written large or small in the Hebrew were once dropped** by
  `fetch_sources.py`. Fixed and re-fetched 2026-09-23; 11 verses changed.
- **The OCP XML splits one verse across several `<unit>` elements.** A verse is
  every unit's `option="0"` reading joined in order. `fetch_ocp.py` does this
  correctly; do not rewrite it casually. Reading only the first unit once
  produced a set of false notes.
- **The Ge'ez English in `sources/english/` is the OCP's translation, not ours.**
  Quote it; never claim to translate Ge'ez.
- **Independent checks are only independent if they don't share an input.**
  Three outside models once "confirmed" a reading taken from the same truncated
  file. Test the source before trusting agreement.
- **The network is open** (tested 2026-10-03): Sefaria, Perseus, Project
  Gutenberg, archive.org, Blue Letter Bible and web search all work. STEPBible
  and academic-bible.com refuse automated access; Beta maṣāḥǝft did not answer.
  Network access is a setting of the cloud environment, not a limit of Claude.
  Outside sources still follow the licence rule below, and a note's claims must
  still be checkable in what `source_text.py` prints.
- **`python-docx` and `playwright` are not preinstalled.** Run
  `pip install python-docx playwright` before `build_docx.py` (do not run
  `playwright install`; the browser is already there), or add the pip line to
  the environment's setup script. Tested 2026-10-03: all 24 Word files built.
- **Licences:** no share-alike or non-commercial sources, except CC BY-SA for the
  Ethiopian-only books (Andrew, 2026-09-23). Details are in `SOURCES.md`.
- **Word files:** `build_docx.py` draws the charts in headless Chromium. In the
  cloud container, run
  `CHROMIUM_PATH=/opt/pw-browsers/chromium python3 build_docx.py`. The `docx/`
  folder is gitignored. Send Word files only when Andrew asks.
- **The map after Genesis 50 is generated** (`books/1-genesis/S2.md`) from
  `maps/fathers/` with `maps/template.html`. Edit its `data.py`, run its
  `make.py` (it needs shapely and Natural Earth, see its docstring), then its
  `quotecheck.py`. The old map after Joshua 24 is retired to
  `archive/journey-map/` (Andrew, 2026-11-08).
- **The picture book after Joshua 24** (`books/6-joshua/S1.md`, *The Taking of
  Ai*) is written by hand. Its captions and picture prompts are in
  `maps/ai/storyboard.md`; Andrew makes the pictures, and they go in
  `docs/img/ai/01.jpg` to `10.jpg`. A page with no picture shows a frame.
- Supplement scripts run because `build_site.py` re-creates them. The Word build
  draws a supplement with no web address, which the map and the book take as
  print mode (the book shows every page), and it puts the book's pictures into
  the page itself.
- **The Visuals tab** (Andrew, 2026-12-24) sits after the last book in the site's
  book list. `build_site.py` fills it from every `books/*/S*.md`, in book order;
  a new visual appears there by itself. Give its front matter an `about:` line,
  the one sentence shown in the list. A visual filed in two books is listed once
  if both files have the same `title:`. Its addresses are `#/visuals/s1`, `s2`…;
  keep the *s* and number, because the Genesis map reads the address.
- **The website caches by a content fingerprint**, so a normal refresh shows
  new chapters once GitHub Pages has deployed.
