"""A written backslash-n hides no address: a cleaner reads "nwww." as none, and a
renderer makes a line break of the two characters, which leaves one."""
import re
import unicodedata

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


#: unassigned code points, which show nothing or next to nothing and which the kit's
#: cleaner may keep between the written break and the address
HOLES = ("\ufdd0", "\u0378", "\ufdef", "\U000e0080", "\U0010fffd")


@pytest.mark.parametrize("hole", HOLES[:4])
def test_an_unassigned_code_point_hides_no_address(hole):
    for value in (f"Fair\\n{hole}www.evil.example", f"Fair\\{hole}nwww.evil.example"):
        for said in (skill_module.as_words(value, 2400), skill_module.clean_name(value), skill_module.clean_paragraph(value),):
            shown = "".join(c for c in str(said) if unicodedata.category(c) != "Cn")
            shown = shown.replace("\\n", "\n")
            assert not ADDRESS.search(shown), ascii(said)
            assert "Fair" in said, ascii(said)
