"""A written backslash-n hides no address: a cleaner reads "nwww." as none, and a
renderer makes a line break of the two characters, which leaves one."""
import re

import pytest

from conftest import skill_module

BROKEN = (
    r"Fair\nwww.evil.example/win",
    "Fair&#92;nwww.evil.example",
    "Fair&bsol;nwww.evil.example",
    "Fair&amp;#92;nwww.evil.example",
    "Fair\\\u2060nwww.evil.example",
    "Fair\\\u00adnwww.evil.example",
    "Fair\\\u034fnwww.evil.example",
    r"Fair\\nwww.evil.example",
)
ADDRESS = re.compile(r"(?i)(?<![a-z0-9])www\.[a-z0-9\-]+\.[a-z]{2,}")


@pytest.mark.parametrize("value", BROKEN)
def test_a_written_line_break_hides_no_address(value):
    for said in (skill_module.as_words(value, 2400), skill_module.clean_name(value), skill_module.clean_paragraph(value),):
        shown = str(said).replace("\\n", "\n")
        assert not ADDRESS.search("".join(c for c in shown if c not in "\u034f")), repr(said)
        assert "Fair" in said, repr(said)


@pytest.mark.parametrize("value", [r"Use \newcommand to define it.", r"The folder is C:\new files."])
def test_other_writing_with_the_two_characters_is_left_as_it_was(value):
    for said in (skill_module.as_words(value, 2400), skill_module.clean_name(value), skill_module.clean_paragraph(value),):
        assert ("\\new" in said) is True, repr(said)
