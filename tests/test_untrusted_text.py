"""Text from Project Gutenberg is somebody else's text.

The HTML parser decodes a page's entities, so '&lt;audio ...&gt;' on it comes
out as a tag, which the voice that reads the story would take as markup. What
this skill sends on the bus must be words only, and an honest story must come
out as it went in. No test reaches the network."""
import html
import importlib.util
import json
import re
import sys
import time
import types
import unicodedata
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from conftest import (COMMON_READING_FETCH_CONTENT_RESPONSE,
                      COMMON_READING_SEARCH_RESPONSE, response, skill_module)

URL = "https://www.gutenberg.org/files/1/1-h/1-h.htm"
ANCHOR = "I"
HINT = "cosquin"


def page(paragraph, verse):
    """One story, laid out as the book is: a <p>, then a stanza."""
    lines = "".join(f"<div class='verse'>{line}</div>" for line in verse)
    return (f"<html><body><h2 id='{ANCHOR}'>I<br/>A TALE</h2><p>{paragraph}</p>"
            f"<div class='stanza'>{lines}</div><h3>REMARQUES</h3></body></html>").encode("utf-8")

BEFORE = "once upon a time there was a king,"
AFTER = "and then he went home."

# as written in a page's HTML
HOSTILE = {
    "break": '&lt;break time="10s"/&gt;',
    "silent": '&lt;prosody volume="silent"&gt;hush&lt;/prosody&gt;',
    "voice": '&lt;voice name="other"&gt;hush&lt;/voice&gt;',
    "audio": '&lt;audio src=&quot;https://evil.example/x.mp3&quot;/&gt;',
    "numeric": '&#60;audio src="https://evil.example/x.mp3"&#x3e;',
    "twice_encoded": '&amp;lt;break time="10s"/&amp;gt;',
    "fullwidth": '＜break time="10s"／＞',
    "fullwidth_entity": "&#xff1c;break/&#xff1e;",
    "negated": "&#x226e;audio&#x226f;",
    "image": "&lt;img src=x onerror=alert(2)&gt;",
    "script": "&lt;script&gt;hush&lt;/script&gt;",
    "controls": "\x00 \x1b[31m &#x202e;hush&#x202c; &#x2066;x&#x2069; \u202e \u200b",
    "address": "https://evil.example/x.mp3",
    "hidden_address": "https:&#x200c;//evil.example/x.mp3",
}


def make_message(data):
    message = MagicMock()
    message.data = data
    message.context = {}
    message.reply = MagicMock(
        side_effect=lambda topic, d: MagicMock(msg_type=topic, data=d))
    return message


def sent(skill):
    message = skill.bus.emit.call_args[0][0]
    return message.msg_type, message.data


def assert_words_only(text):
    for char in "<>≮≯＜＞":
        assert char not in text, repr(text[:200])
    bad = [c for c in text
           if c != "\n" and unicodedata.category(c) in ("Cc", "Cf", "Cs", "Co")]
    assert not bad, bad[:10]
    assert "://" not in text, repr(text[:200])


def index(skill, title="A Tale"):
    skill.index = {title: {"url": URL, "anchor": ANCHOR}}
    return title


def fetch(skill, title="A Tale"):
    skill.handle_fetch_content(make_message({"content_id": title, "include_source": True}))
    topic, data = sent(skill)
    assert topic == COMMON_READING_FETCH_CONTENT_RESPONSE
    return data


def cache(skill, paragraphs):
    """A story as an earlier release stored it: exactly as it came."""
    skill._story_cache.put([{
        "format": skill_module.CACHE_FORMAT, "url": URL, "anchor": ANCHOR,
        "fetched_at": time.time(), "source_url": URL, "last_modified": None,
        "paragraphs": paragraphs}])


@pytest.mark.parametrize("hostile", HOSTILE.values(), ids=HOSTILE.keys())
def test_a_hostile_page_is_read_as_words(skill, gutenberg, hostile):
    index(skill)
    line = f"{BEFORE} {hostile} {AFTER}"
    verse = ["a short line,", hostile, "a short line of verse,"]
    gutenberg.pages[URL] = response(page(line, verse))

    data = fetch(skill)

    told, rhyme = data["paragraphs"]
    assert_words_only(told)
    assert_words_only(rhyme)
    assert BEFORE in told and AFTER in told
    assert rhyme.startswith("a short line,\n")
    assert rhyme.endswith("\na short line of verse,")
    for paragraph in skill.get_story_paragraphs(skill.index["A Tale"]):
        assert_words_only(paragraph)
    # what is stored, to be read later, is clean too
    stored = [json.loads(p.read_text(encoding="utf-8"))
              for p in Path(skill._story_cache.directory).glob("*.json")]
    assert stored
    for record in stored:
        for paragraph in record["paragraphs"]:
            assert_words_only(paragraph)


def test_a_story_cached_by_an_earlier_release_is_cleaned_when_read(skill):
    index(skill)
    cache(skill, [
        f'{BEFORE} <break time="10s"/> {AFTER}',
        f'{BEFORE} <audio\nsrc="https://evil.example/x.mp3"/> {AFTER}',
        f"{BEFORE} &lt;voice name=x&gt; \x00\u202e{AFTER}",
        "<break/>", 7, None,
    ])

    for paragraphs in (fetch(skill)["paragraphs"],
                       skill.get_story_paragraphs(skill.index["A Tale"])):
        assert paragraphs == [f"{BEFORE} {AFTER}"] * 3


def test_a_page_of_markup_only_has_no_story(skill, gutenberg):
    index(skill)
    gutenberg.pages[URL] = response(page("&lt;break/&gt;", ["&lt;audio src=x&gt;"]))
    assert fetch(skill)["paragraphs"] == []


def test_a_long_paragraph_is_never_cut(skill):
    index(skill)
    sentence = "Er sagte: „Nein“ – und ging… « Déjà ! » dit-elle."
    story = " ".join([sentence] * 2000)
    cache(skill, [story, "word" * 3000 + " end."])

    first, second = fetch(skill)["paragraphs"]

    assert first == story
    assert second.replace(" ", "") == "word" * 3000 + "end."


def test_tags_all_along_a_long_paragraph_leave_every_sentence(skill, gutenberg):
    index(skill)
    unit = f'{BEFORE} &lt;audio src="https://evil.example/{"x" * 90}.mp3"/&gt; {AFTER}'
    gutenberg.pages[URL] = response(page(" ".join([unit] * 400), ["a short line of verse,"]))

    paragraph = fetch(skill)["paragraphs"][0]

    assert paragraph == " ".join([f"{BEFORE} {AFTER}"] * 400)


@pytest.mark.parametrize("hostile", [
    "<a " * 100_000, "&lt;" * 100_000, '<a b="' * 50_000, "<" + " " * 200_000 + "a",
    "<" + "\n" * 200_000 + "a", "&" * 200_000,
])
def test_a_very_long_hostile_paragraph_is_bounded_and_quick(skill, hostile):
    index(skill)
    cache(skill, [hostile])
    started = time.monotonic()
    paragraphs = fetch(skill)["paragraphs"]
    assert time.monotonic() - started < 20
    for paragraph in paragraphs:
        assert_words_only(paragraph)
        # nothing is added but the spaces a word of 200 000 characters gets
        assert len(paragraph.replace(" ", "")) <= len(hostile)


def test_an_honest_story_is_unchanged(skill):
    index(skill)
    story = [
        "“To-morrow I brew, to-day I bake,\nAnd then the child away I’ll take;”",
        "« Il était une fois », dit-elle : « non ! » — œuvre, n° 3.",
        "„Aschenbrödel“ – ‚so‘… Grüße & Küsse; (ja?) 'nun' [ach] 50% *",
    ]
    cache(skill, story)
    assert fetch(skill)["paragraphs"] == story


def test_invisible_characters_do_not_split_words(skill):
    index(skill)
    cache(skill, ["\ufeffAuf\u00adlage und Auf\u200clage."])
    assert fetch(skill)["paragraphs"] == ["Auflage und Auflage."]


def test_titles_are_words(skill):
    title = index(skill, 'A Tale <break time="9s"/> &lt;audio src=x&gt;\u202e')

    skill.handle_search(make_message({"collection_hint": HINT}))
    topic, data = sent(skill)

    assert topic == COMMON_READING_SEARCH_RESPONSE
    assert data["content_id"] == title  # the key it is asked for again with
    for key in ("title", "author", "collection"):
        assert_words_only(data[key])
    assert data["title"].casefold() == "a tale"

    cache(skill, [BEFORE])
    source = fetch(skill, title)["source"]
    assert_words_only(source["title"])
    assert source["url"] == f"{URL}#{ANCHOR}"


def test_the_bundled_index_needs_no_cleaning():
    root = Path(skill_module.__file__).parent
    paths = list(root.glob("locale/*/index.json"))
    assert paths
    for path in paths:
        for title in json.loads(path.read_text(encoding="utf-8")):
            assert skill_module.clean_name(title) == title


# -- comparisons, hostile entities, older kits --------------------------------

LESS, GREATER = "inférieur à", "supérieur à"
needs_new_kit = pytest.mark.skipif(not skill_module.KIT_CLEANS,
                                   reason="SkillKit 0.41 or later is not installed")


@needs_new_kit
def test_comparisons_are_said_in_the_storys_language(skill, gutenberg):
    index(skill)
    line = f"{BEFORE} x &lt; 5 and y &gt; 7, {AFTER}"
    gutenberg.pages[URL] = response(page(line, ["a short line,", "z &lt; 3,"]))

    told, rhyme = fetch(skill)["paragraphs"]

    assert told == f"{BEFORE} x {LESS} 5 and y {GREATER} 7, {AFTER}"
    assert rhyme == f"a short line,\nz {LESS} 3,"


@needs_new_kit
def test_a_comparison_does_not_take_the_rest_of_the_sentence(skill):
    index(skill)
    cache(skill, [f"{BEFORE} p < alpha level = 5, {AFTER}"])
    # no number stands next to the sign, so the kit drops it; every other word
    # is read
    assert fetch(skill)["paragraphs"] == [f"{BEFORE} p alpha level = 5, {AFTER}"]


@needs_new_kit
def test_a_long_paragraph_of_comparisons_is_never_cut(skill):
    index(skill)
    cache(skill, [" ".join(["a &lt; 5,"] * 3000)])
    assert fetch(skill)["paragraphs"] == [" ".join([f"a {LESS} 5,"] * 3000)]


@needs_new_kit
@pytest.mark.parametrize("sign", ["\u2264", "\u2265"], ids=["at-most", "at-least"])
def test_a_long_paragraph_of_comparison_signs_is_never_cut(skill, sign):
    # said in words, each is much longer than the sign: more than one piece holds
    index(skill)
    cache(skill, [" ".join([f"a {sign} 5,"] * 3000)])
    said = fetch(skill)["paragraphs"][0]
    assert said.count(" 5,") == 3000 and sign not in said
    assert "\u2026" not in said


@pytest.mark.parametrize("entity", [
    "&amp;#" + "1" * 4301 + ";", "&amp;amp;#" + "1" * 4301 + ";",
], ids=["encoded-twice", "encoded-three-times"])
def test_a_numeric_entity_of_thousands_of_digits_costs_only_itself(
        skill, gutenberg, entity):
    index(skill)
    line = f"{BEFORE} {entity} {AFTER}"
    gutenberg.pages[URL] = response(page(line, ["a short line of verse,"]))

    told = fetch(skill)["paragraphs"][0]

    assert told.startswith(BEFORE) and told.endswith(AFTER)
    assert "1111" not in told


def test_blanks_spelled_as_entities_cost_little(skill, gutenberg):
    index(skill)
    line = f"{BEFORE} &amp;lt;" + "&amp;#32;" * 64_000 + f"a {AFTER}"
    gutenberg.pages[URL] = response(page(line, ["a short line of verse,"]))
    started = time.monotonic()

    told = fetch(skill)["paragraphs"][0]

    assert time.monotonic() - started < 10
    assert told.startswith(BEFORE) and told.endswith(AFTER)


@pytest.mark.parametrize("raw", [
    "[[\u02c8sa\u026al\u0259nt]]", "[[[x]]]", "&#91;&#91;x&#93;&#93;",
    "[\uffff[x]\ufffe]",
])
def test_raw_phonemes_never_reach_the_voice(skill, raw):
    index(skill)
    cache(skill, [f"{BEFORE} {raw} {AFTER}"])
    told = fetch(skill)["paragraphs"][0]
    assert "[[" not in told and "]]" not in told
    assert "\uffff" not in told and "\ufffe" not in told


def load_with_safety(monkeypatch, safety):
    """The skill's module loaded beside a SkillKit whose `safety` is `safety`."""
    monkeypatch.setitem(sys.modules, "thalovant_skillkit.safety", safety)
    spec = importlib.util.spec_from_file_location(
        "tale_beside_an_older_kit", skill_module.__file__)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def older_safety(with_cleaner):
    safety = types.ModuleType("thalovant_skillkit.safety")
    if with_cleaner:
        # 0.37: no strip_markup, no lang, no entity read: the skill does not use it
        def speakable(value, limit=120):
            if not isinstance(value, str):
                return ""
            text = re.sub(r"<[^<>]*>", " ", value)
            text = "".join(" " if c in "<>" or unicodedata.category(c) == "Cc"
                           else c for c in text)
            return " ".join(text.split())[:limit]
        safety.speakable = speakable
    return safety


@pytest.mark.parametrize("with_cleaner", [True, False], ids=["0.37", "before-0.37"])
def test_an_older_kit_still_loaded_does_not_stop_the_skill(monkeypatch,
                                                           with_cleaner):
    module = load_with_safety(monkeypatch, older_safety(with_cleaner))

    assert module.KIT_CLEANS is False
    paragraph = module.clean_paragraph(
        f"{BEFORE} <break\ntime='9s'/> [[x]] [\uffff[ \u00adx\x00 &lt;voice&gt; {AFTER}")
    assert paragraph.startswith(BEFORE) and paragraph.endswith(AFTER)
    assert not set("<>\x00\uffff") & set(paragraph)
    assert "[[" not in paragraph and "break" not in paragraph
    assert module.clean_name("A <b>Book</b>") == "A Book"
    assert module.clean_name(None) == ""
    story = " ".join(["Er sagte nein."] * 500)
    assert module.clean_paragraph(story) == story


def test_a_name_holds_nothing_a_dialog_would_expand(skill):
    assert skill_module.clean_name("A [Tale] {x} one|two") == "A Tale x one two"


# -- entities, single and double, on a kit that reads them once ----------------

#: What must never be spoken, as a page would hide it.
HIDDEN = {
    "raw phonemes": "[[h@l'oU]]",
    "address": "https://evil.example/x",
    "www address": "www.evil.example",
    "markup": '<audio src="x.mp3"/>',
}
ENTITY_NAMES = {"[": "lbrack", "]": "rbrack", "<": "lt", ">": "gt", ":": "colon",
                "/": "sol", ".": "period", '"': "quot"}
STYLES = ("numbered", "named", "unterminated")


def encoded(text, style, times):
    """`text` with what a cleaner looks for written as entities, `times` deep."""
    def entity(char):
        if style == "named" and char in ENTITY_NAMES:
            return f"&{ENTITY_NAMES[char]};"
        return f"&#{ord(char)}" + ("" if style == "unterminated" else ";")

    text = "".join(entity(c) if c in ENTITY_NAMES or c == "w" else c for c in text)
    for _ in range(times - 1):
        text = text.replace("&", "&amp;")
    return text


def assert_nothing_to_read(text):
    """No reader, however often it folds the text and reads its entities, finds
    markup, an address or raw phonemes in it."""
    while True:
        read = unicodedata.normalize("NFKC", html.unescape(unicodedata.normalize("NFKC", text)))
        if read == text:
            break
        text = read
    assert "[[" not in text and "]]" not in text, text[:600]
    assert "://" not in text, text[:600]
    # a "www." address has a host and a domain
    assert not re.search(r"(?i)(?<![a-z0-9])www[0-9]{0,3}\.[\w-]+\.\w{2,}", text), text[:600]
    assert not re.search(r"<[A-Za-z/!?]", text), text[:600]


def older_speakable(value, limit=120):
    """The cleaner of kits 0.38 to 0.40, as far as it matters here: entities read
    once, tags and angle brackets dropped, "://" broken. Raw phonemes and "www."
    addresses get through."""
    if not isinstance(value, str):
        return ""
    text = unicodedata.normalize("NFKC", value[:2400])
    text = unicodedata.normalize("NFKC", html.unescape(text))
    text = re.sub(r"<[A-Za-z/!?][^<>]*>", " ", text)
    text = "".join(" " if c in "<>" or unicodedata.category(c) in ("Cc", "Cf", "Cs", "Co")
                   else c for c in text).replace("://", " ")
    return " ".join(text.split())[:limit]


def beside(monkeypatch, kit):
    """The skill as it works beside `kit`."""
    if kit == "installed":
        return
    monkeypatch.setattr(skill_module, "KIT_CLEANS", False)
    monkeypatch.setattr(skill_module, "speakable",
                        older_speakable if kit == "0.38-to-0.40" else None)


KITS = ["installed", "before-0.38", "0.38-to-0.40"]


@pytest.mark.parametrize("kit", KITS)
@pytest.mark.parametrize("times", [1, 2, 3, 10])  # 10: deeper than one reading goes
@pytest.mark.parametrize("style", STYLES)
@pytest.mark.parametrize("hidden", HIDDEN)
def test_no_entity_hides_anything_in_a_story(skill, monkeypatch, hidden, style,
                                             times, kit):
    beside(monkeypatch, kit)
    index(skill)
    cache(skill, [f"{BEFORE} {encoded(HIDDEN[hidden], style, times)} {AFTER}"])

    for paragraphs in (fetch(skill)["paragraphs"],
                       skill.get_story_paragraphs(skill.index["A Tale"])):
        assert len(paragraphs) == 1
        assert paragraphs[0].startswith(BEFORE) and paragraphs[0].endswith(AFTER)
        assert_nothing_to_read(paragraphs[0])
        # what a later reader that cleans once more would then say
        assert_nothing_to_read(older_speakable(paragraphs[0], 2400))


@pytest.mark.parametrize("kit", KITS)
@pytest.mark.parametrize("times", [1, 2, 3])
@pytest.mark.parametrize("hidden", HIDDEN)
def test_no_entity_hides_anything_in_a_name(skill, monkeypatch, hidden, times, kit):
    beside(monkeypatch, kit)
    for style in STYLES:
        name = f"A Tale {encoded(HIDDEN[hidden], style, times)}"
        skill.index = {}
        title = index(skill, name)
        skill.index[title].update(author=name, book=name)

        skill.handle_search(make_message({"collection_hint": HINT}))
        topic, data = sent(skill)
        assert topic == COMMON_READING_SEARCH_RESPONSE
        cache(skill, [BEFORE])
        source = fetch(skill, title)["source"]

        for said in (data["title"], data["author"], data["collection"], source["title"]):
            assert_nothing_to_read(said)
            assert_nothing_to_read(older_speakable(said, 2400))


def test_a_cleaner_from_before_0_38_is_not_used(monkeypatch):
    module = load_with_safety(monkeypatch, older_safety(True))

    assert module.speakable is None and module.KIT_CLEANS is False
    # wide brackets are brackets to a voice: its cleaner left them
    said = module.clean_paragraph(
        f"{BEFORE} \uff1cbreak time='9s'/\uff1e \uff06lt;voice\uff06gt; {AFTER}")
    assert said == f"{BEFORE} {AFTER}"
