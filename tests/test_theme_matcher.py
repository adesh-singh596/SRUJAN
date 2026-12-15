"""
Theme matcher rules (intelligence/themes.py + sample_data/taxonomy.json). Owner: Member D.

Offline: no backend needed. These pin the behaviour that the codebook (docs/LABELING_GUIDE.md) asks for,
so a later keyword change cannot quietly undo it.
"""
import json

import pytest

from helpers import REPO_ROOT

themes = pytest.importorskip("intelligence.themes")
get_theme = themes.get_theme
TAXONOMY = json.loads((REPO_ROOT / "sample_data" / "taxonomy.json").read_text(encoding="utf-8"))
IDS = [t["id"] for t in TAXONOMY["themes"]]


@pytest.mark.parametrize("text", [
    "The app crashed twice at checkout today",   # crash -> crashed
    "App keeps crashing on the menu",             # already a keyword
    "It crashes every time I open the cart",      # crash -> crashes
])
def test_a_keyword_matches_its_word_forms(text):
    assert get_theme(text)[0] == "app_performance"


def test_short_keywords_stay_exact():
    """`tip` must not match `tips` or `tipping` by accident (keywords under 4 letters get no endings)."""
    assert get_theme("Any tips for ordering faster?")[0] != "delivery_partner"


@pytest.mark.parametrize("text, expected", [
    ("Delivered 50 minutes late and the pasta was already cold", "late_delivery"),        # cause beats effect
    ("Order 40 minute late aaya, khana bhi thanda ho gaya tha", "late_delivery"),
    ("Can you add Google Pay as a payment option?", "app_features"),                       # rule (a)
])
def test_ties_follow_the_codebook(text, expected):
    assert get_theme(text)[0] == expected


def test_tie_order_lists_every_theme_once():
    order = TAXONOMY.get("tie_order", [])
    assert sorted(order) == sorted(IDS), "tie_order must name each theme exactly once"


@pytest.mark.parametrize("text", ["Hello", "Is QuickBite available in Satara?", "Overall a decent experience"])
def test_off_topic_lines_stay_uncertain(text):
    assert get_theme(text)[0] == "uncertain"


@pytest.mark.parametrize("word", ["food", "restaurant", "khana", "baar baar"])
def test_generic_words_are_not_keywords(word):
    """Words that appear in almost every food-delivery sentence pull rows into the wrong theme."""
    all_keywords = {k.lower() for t in TAXONOMY["themes"] for k in t["keywords"]}
    assert word not in all_keywords
