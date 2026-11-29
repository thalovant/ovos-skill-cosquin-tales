Last Edit: Claude Sonnet 5.5 - 2026-11-29 - Motive: Check the story cleaning against the released SkillKit 0.41.0.

# Maintenance report (Thalovant fork)

## 2026-11-29: a finding of the second review (same unreleased version)

An unassigned code point between a written backslash-n and a `www.` address no longer hides the
address. A test that failed before the fix: `test_written_breaks.py`. Nothing was run against a
live hub or service.

AI model: Claude Sonnet 5.5 (`claude-sonnet-5-5`), Claude Code. No one has reviewed this change; nothing was merged, tagged, released or deployed.

## 2026-11-29: a written backslash-n hid an address (same unreleased build)

An independent review of related pull requests showed that a written backslash-n hides a "www."
address from the cleaner; this skill's merged cleaner had the same fault. A written backslash-n,
also as an entity (`&#92;n`), no longer hides a `www.` address from the cleaner: "nwww." is no
address, and the line break a renderer or a reader makes of the two characters left a plain one.
Tests that failed before the fix: `tests/test_written_breaks.py`. Nothing was run against a live
hub or service.

AI model: Claude Sonnet 5.5 (`claude-sonnet-5-5`), Claude Code. No one has reviewed this change; nothing was merged, tagged, released or deployed.

## 2026-11-29 - Checked against the released SkillKit 0.41.0 (same unreleased build)

**Why.** One test expected a draft rule: the released kit says a comparison
sign only next to a number. The check also found that with 0.41 a long paragraph
holding many "\u2264" or "\u2265" signs was cut short (said in words they outgrew
the piece the cleaner keeps), and that beside an older kit a title or a name
encoded twice came out as an entity, which a later reading turns into `[[` or a
tag, `www.` addresses passed, and the cleaner of kit 0.37, which reads no entity
and leaves wide brackets, was used as it was.

**Change.**

- With 0.41 `strip_markup` runs over every whole paragraph, so comparisons are
  said before it is cut into pieces.
- Beside an older kit no `&` is left to start an entity, no `://` or `www.`
  address stays, brackets are broken last and the length is held (the last pass
  the released kit's reference gives). A kit before 0.38 is treated as one with
  no cleaner, and the skill's own fallback folds wide forms (NFKC) first.

**Releasing.** The runtime images hold thalovant-skillkit 0.40.0 and the floor
stays `>=0.38.2`: nothing here needs 0.41, which only adds the spoken
comparisons and leaves ordinary writing as written.

**Verification.** `pytest tests` on Python 3.11 and 3.12: 346 passed with
thalovant-skillkit 0.41.0 from PyPI, 341 passed and 5 skipped with 0.40.0 (and with 0.38.2 on
3.11). A randomised run beside the real releases 0.36.1 to 0.40.0 found no
markup, address or raw phonemes. This repository's workflow runs only for
`main`, so no CI runs on the `thalovant` branch. No hub or voice was used.

**Transparency Report.** AI Model: Claude Sonnet 5.5 (`claude-sonnet-5-5`) in
Claude Code. Actions Taken: ran the suite on both kits, made the fixes, wrote the
tests and this entry. Oversight: no human reviewed this before it was pushed; not
merged, tagged or released by the AI.

## 2026-11-28 - Review fixes to the story cleaning (same unreleased build)

**Why.** A review of the change below found that a page could stall the whole
runtime (blanks spelled as entities made the tag search quadratic, holding the
interpreter for tens of seconds), that one numeric entity of thousands of digits
raised an error which cost every story of the book and fetched it again on each
request, that comparison signs were dropped, that `[[ ]]` (raw phonemes to a
voice) got through, and that the module failed to load beside a SkillKit 0.37
still in memory.

**Change.**

- Entities are read safely and until none is left; blanks are collapsed again
  after that, so the search for tags stays quick.
- Nothing new is imported unguarded: the loaded `speakable` is asked whether it
  takes `lang` (SkillKit 0.41). If it does, it and `strip_markup` do the whole
  job and comparisons are said in `fr-FR`. If not, `speakable` is used as it is
  and `[[`, U+FFFE and U+FFFF are closed here.
- A title or a book's name loses `[]{}|`, which a dialog line would expand.

**Releasing.** The runtime should hold thalovant-skillkit 0.41 or later; with an
older one comparison signs are still dropped. The version stays
`thalovant.4`, which has not been tagged.

**Verification.** `pytest tests` on Python 3.11 and 3.12: 160 passed and
3 skipped with thalovant-skillkit 0.40.0 (and 0.38.2 on 3.12), 163 passed
with the 0.41.0 pull request (thalovant/thalovant-skillkit#81 at 712590f, not
released). The new tests fail on the previous commit. No hub or voice was used.

**Transparency Report.** AI Model: Claude Sonnet 5.5 (`claude-sonnet-5-5`) in
Claude Code. Actions Taken: reviewed the change, fixed the findings, wrote the
tests and this entry, ran the suite. Oversight: no human reviewed this before it
was pushed; not merged, tagged or released by the AI.

## 2026-11-28 - Story text is cleaned of markup

**Why.** The HTML parser decodes a page's entities, so text such as
`&lt;break time="10s"/&gt;` or `&lt;audio src=...&gt;` on a Gutenberg page (or
its mirror) left this skill as a real tag in `paragraphs`. The reading
pipeline speaks those paragraphs, and Thalovant voice clients read tags in an
utterance as SSML. Control and bidirectional characters and addresses passed
through the same way, and the story cache stored them.

**Change.**

- Paragraphs and stanzas are cleaned with `thalovant_skillkit.safety` as they
  are extracted, so the cache holds clean text, and again when they are sent or
  returned, so a story cached by an earlier release is cleaned too.
  `CACHE_FORMAT` stays: an honest story extracts to the same text, and no book
  has to be fetched again.
- Lines of verse stay lines. A paragraph longer than the cleaner reads at once
  is cleaned in pieces; nothing is cut off. Soft hyphens and zero width
  characters are removed rather than turned into spaces.
- Titles, authors and book names in replies are cleaned; `content_id` is not,
  as it is the key a story is asked for with.
- Side effects: angle brackets are dropped and an address loses its `://`.
  A SkillKit before 0.41 also folds compatibility characters (NFKC), so a
  printed fraction or a superscript reads in its plain form.
- `requirements.txt` gains `thalovant-skillkit>=0.38.2`, which needs Python
  3.11: `python_requires` and the test matrix start there (3.9 is dropped).
- Version `0.1.4+thalovant.4`.

**Releasing.** Tag the merged commit `v0.1.4+thalovant.4`, build the wheel
from the tag, have a Thalovant admin upload it to the fork's catalog row, and
move the runtime attachments to `==0.1.4+thalovant.4`. The runtime must run
Python 3.11 or later and be able to install or already hold
`thalovant-skillkit`.

**Verification.** `pytest tests`: 150 passed on Python 3.11 and 3.12 with
`thalovant-skillkit` 0.40.0, and on 3.11 with 0.38.2. 28 tests are new
(`tests/test_untrusted_text.py`); 23 of them fail on the previous code. The
stories in `tests/fixtures/` extract to the same text as before. Not checked
against the full books, a hub or a voice.

**Transparency Report.** AI Model: Claude Sonnet 5.5 (`claude-sonnet-5-5`) in
Claude Code. Actions Taken: wrote the cleaning, the tests, the version,
dependency and documentation changes; ran the test suite. Oversight: no human
reviewed this before the pull request; not merged, tagged or released by the AI.

## 2026-11-07 - Thalovant builds carry a local version label

**Why.** Thalovant's Story Time runtime installed this fork from Git
(`git+https://github.com/thalovant/ovos-skill-cosquin-tales.git@d756874`), and that install is
the reason its pod mounted a GitHub credential. The runtime can install a pinned
wheel from Thalovant's private skill index instead, but this fork's version
(`0.1.4`) is also on PyPI as upstream's release, with different code. uv
reads the index beside PyPI, so a wheel with the same number could lose to
upstream's.

**Change.**

- `version.py` gains `VERSION_LOCAL = "thalovant.1"`, and `setup.py`'s
  `get_version()` appends it: the build is `0.1.4+thalovant.1`. PyPI never
  accepts a local version, so `==0.1.4+thalovant.1` can only match Thalovant's
  wheel.
- `publish.yml` (upstream's PyPI release) ignores `v*+thalovant.*` tags.
- `tests/test_version.py` checks the built version: upstream's public number
  from `version.py`, then `thalovant.N`, in canonical PEP 440 form.

**Releasing.** Tag the commit `v0.1.4+thalovant.1`, build the wheel from the tag
(`python -m build --wheel`), and have a Thalovant admin upload it to the
fork's catalog row with `POST /v1/marketplace/skills/{id}/versions`
(multipart). This public fork cannot call the private reusable release
workflow in `thalovant/skill-index`, so there is no release workflow here.
Any later Thalovant release of new code bumps `N`; the index refuses a second
wheel under the same version.

**Verification.** `pytest tests` on Python 3.12: 119 passed (with `requirements-test.txt`). `python setup.py --version` prints `0.1.4+thalovant.1`. The wheel built from this branch, `ovos_skill_cosquin_tales-0.1.4+thalovant.1-py3-none-any.whl`, holds the same files as a wheel built from the live commit `d756874` except `version.py`, and passes the Thalovant API's `validate_wheel`. uv resolves `==0.1.4+thalovant.1` to it with PyPI beside the index.

**Transparency Report.** AI Model: Claude Opus 5.5 (`claude-opus-5-5`) in
Claude Code. Actions Taken: wrote the version label, the tag filter, the test
and this report; ran the test suite. Oversight: prepared for the owner's
review as a pull request; not merged or released by the AI.

## Publisher maintenance

Local release 3 can read the same indexed book from Project Gutenberg's Literary Archive Foundation mirror when its primary website is temporarily unavailable. The provider respects Retry-After, limits each download, and caches the source URL alongside the paragraphs. Browser previews link to the chapter on the host that supplied its text. Earlier cache entries use their original Gutenberg URL.
