"""Offline unit tests for Task 1 Bangla/Banglish text normalization."""

from __future__ import annotations

import json
import unicodedata
from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from triage.nlp.normalize import (
    ABBREVIATIONS,
    NormalizedText,
    normalize_for_matching,
    normalize_text,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
ALIASES_PATH = REPO_ROOT / "data" / "graph" / "location_aliases.json"


def test_original_preserved_exactly() -> None:
    """The original field keeps spaces, tabs and line breaks exactly."""
    raw = "  বুকে   ব্যথা  নেই \r\n\r\n  শ্বাস নিতে কষ্ট হচ্ছে\t।  "
    result = normalize_text(raw)
    assert result.original == raw
    assert result.normalized == "বুকে ব্যথা নেই\nশ্বাস নিতে কষ্ট হচ্ছে।"


def test_normalized_text_is_frozen_and_has_two_fields() -> None:
    """NormalizedText stores original and normalized and cannot be mutated."""
    result = normalize_text("Hi")
    assert isinstance(result, NormalizedText)
    assert result == NormalizedText(original="Hi", normalized="Hi")
    with pytest.raises(FrozenInstanceError):
        result.normalized = "changed"  # type: ignore[misc]


def test_digits_converted_from_all_three_scripts_and_mixed() -> None:
    """Bengali, Arabic-Indic and Extended Arabic-Indic digits map to ASCII."""
    assert normalize_text("০১২৩৪৫৬৭৮৯").normalized == "0123456789"
    assert normalize_text("٠١٢٣٤٥٦٧٨٩").normalized == "0123456789"
    assert normalize_text("۰۱۲۳۴۵۶۷۸۹").normalized == "0123456789"
    assert normalize_text("৬5 ٣7 ۵9").normalized == "65 37 59"


def test_equivalent_unicode_forms_become_identical() -> None:
    """NFC makes equivalent Bangla letter forms and split vowel signs match."""
    composed = "\u09df"  # য় as one code point
    decomposed = "\u09af\u09bc"  # য + nukta
    expected_yya = unicodedata.normalize("NFC", composed)
    assert normalize_text(composed).normalized == expected_yya
    assert normalize_text(decomposed).normalized == expected_yya
    assert normalize_text("\u09dc").normalized == unicodedata.normalize("NFC", "\u09dc")
    assert (
        normalize_text("\u09a1\u09bc").normalized == normalize_text("\u09dc").normalized
    )
    assert normalize_text("\u09c7\u09be").normalized == "\u09cb"  # ে + া = ো
    assert normalize_text("\u09cb").normalized == "\u09cb"


def test_invisible_characters_removed() -> None:
    """Zero-width and BOM characters are removed before the final NFC pass."""
    raw = "বু\u200bকে \u200cব্যথা\u200d \u2060নেই\ufeff।"
    assert normalize_text(raw).normalized == "বুকে ব্যথা নেই।"


def test_whitespace_crlf_blank_lines_and_empty_input() -> None:
    """Spaces collapse, blank lines go, CRLF/CR become LF, empty stays empty."""
    raw = "  প্রথম লাইন\t\tদ্বিতীয়  \r\n\r\n   \r\nতৃতীয়\u00a0লাইন  \rশেষ  "
    assert normalize_text(raw).normalized == ("প্রথম লাইন দ্বিতীয়\nতৃতীয় লাইন\nশেষ")
    assert normalize_text("").normalized == ""
    assert normalize_text("   \t\n \u00a0\r\n  ").normalized == ""


def test_punctuation_rules() -> None:
    """Danda, quotes, dashes, ellipsis, spacing and repeat collapse work."""
    assert normalize_text("বুকে ব্যথা।").normalized == "বুকে ব্যথা।"
    assert normalize_text("হ্যাঁ॥").normalized == "হ্যাঁ।"
    assert normalize_text("থামুন\u09f7").normalized == "থামুন।"
    assert normalize_text("থামুন | এখন").normalized == "থামুন। এখন"
    assert normalize_text("\u201cহ্যাঁ\u201d \u2018না\u2019").normalized == "\"হ্যাঁ\" 'না'"
    assert normalize_text("10\u201330 \u2014 5\u22123").normalized == ("10-30 - 5-3")
    assert normalize_text("অপেক্ষা করুন\u2026 এখন").normalized == ("অপেক্ষা করুন... এখন")
    assert normalize_text("ব্যথা , কষ্ট ! কি ? জানি না .").normalized == (
        "ব্যথা, কষ্ট! কি? জানি না."
    )
    assert normalize_text("হ্যাঁ,ঠিক আছে!তাই না?").normalized == ("হ্যাঁ, ঠিক আছে! তাই না?")
    assert normalize_text("সাহায্য!!! দ্রুত?? হ্যাঁ।।").normalized == ("সাহায্য! দ্রুত? হ্যাঁ।")
    assert normalize_text("এক..দুই...তিন").normalized == "এক.. দুই... তিন"


def test_spaced_repeated_marks_collapse_in_one_pass() -> None:
    """Repeated marks separated by spaces collapse, and stay stable."""
    cases = {
        "help ! ! !": "help!",
        "কি ? ?": "কি?",
        "ব্যথা । । শ্বাস": "ব্যথা। শ্বাস",
        "ব্যথা , , কষ্ট": "ব্যথা, কষ্ট",
    }
    for raw, expected in cases.items():
        once = normalize_text(raw).normalized
        assert once == expected
        assert normalize_text(once).normalized == once


def test_marks_between_a_number_and_text_get_a_space() -> None:
    """A number next to a sentence mark does not join two statements."""
    cases = {
        "বয়স ৬৫.বুকে ব্যথা": "বয়স 65. বুকে ব্যথা",
        "age 65.chest pain": "age 65. chest pain",
        "mirpur,10": "mirpur, 10",
        "mirpur.10": "mirpur. 10",
    }
    for raw, expected in cases.items():
        expected_nfc = unicodedata.normalize("NFC", expected)
        assert normalize_text(raw).normalized == expected_nfc


def test_closing_quotes_and_brackets_stay_attached() -> None:
    """No space is added between a mark and a closing quote or bracket."""
    for raw in ("(ব্যথা।)", '"help!"', "[ok.]"):
        assert normalize_text(raw).normalized == raw


def test_numbers_are_not_split() -> None:
    """Decimal, thousands, time and ratio numbers stay unchanged."""
    for raw in ("37.5", "1,000", "10:30", "65/70"):
        assert normalize_text(raw).normalized == raw
    raw = "৩৭.৫ এবং ১,০০০ এ ১০:৩০, ৬৫/৭০"
    assert normalize_text(raw).normalized == "37.5 এবং 1,000 এ 10:30, 65/70"


def test_abbreviations_off_by_default_and_on_when_requested() -> None:
    """Abbreviations are kept by default and expanded only when requested."""
    raw = "65yrs old, y/o child in hosp, amb needed"
    assert normalize_text(raw).normalized == raw
    assert normalize_text(raw, expand_abbreviations=True).normalized == (
        "65 years old, years old child in hospital, ambulance needed"
    )


def test_abbreviations_mapping_is_exact_and_read_only() -> None:
    """Only the five approved abbreviations exist, and the map is read-only."""
    assert dict(ABBREVIATIONS) == {
        "y/o": "years old",
        "yr": "years",
        "yrs": "years",
        "hosp": "hospital",
        "amb": "ambulance",
    }
    with pytest.raises(TypeError):
        ABBREVIATIONS["acc"] = "accident"  # type: ignore[index]


def test_abbreviations_are_whole_words_only() -> None:
    """Whole-word matching is case-insensitive and leaves larger words alone."""
    unchanged = "hospital lamb ambulance hospitable ambiguous"
    assert normalize_text(unchanged, expand_abbreviations=True).normalized == unchanged
    assert (
        normalize_text("65yrs 10yr HOSP Amb", expand_abbreviations=True).normalized
        == "65 years 10 years hospital ambulance"
    )
    assert normalize_text("Y/O", expand_abbreviations=True).normalized == ("years old")


def test_case_kept_by_normalize_text_and_lowered_for_matching() -> None:
    """normalize_text keeps case; normalize_for_matching lowercases at the end."""
    raw = "Mirpur 10 e Ekjon Unconscious Hoye Geche"
    assert normalize_text(raw).normalized == raw
    assert normalize_for_matching(raw) == raw.lower()
    assert normalize_for_matching("65YRS OLD") == "65 years old"


def test_negation_and_uncertainty_words_unchanged() -> None:
    """Negation, uncertainty and symptom words are never changed or removed."""
    raw = "বুকে ব্যথা নেই, জ্ঞান আছে কি না জানি না।"
    assert normalize_text(raw).normalized == raw
    assert normalize_for_matching(raw) == raw
    english = "No chest pain, not breathing? I do not know."
    assert normalize_text(english).normalized == english
    symptoms = "বুকে ব্যথা, শ্বাস নিতে কষ্ট, জ্ঞান আছে"
    assert normalize_text(symptoms).normalized == symptoms
    for word in ("নেই", "না", "হয়নি", "nei", "na", "not", "no", "জানি না"):
        output = normalize_text(f"রোগী {word} বলেছেন।").normalized
        assert word in output
    banglish = "buke betha nei, jor hoyni"
    assert normalize_text(banglish).normalized == banglish
    assert normalize_for_matching(banglish) == banglish


def test_normalizing_twice_equals_normalizing_once() -> None:
    """Both public functions are idempotent on every sample."""
    samples = [
        "  মিরপুর ১০ , ৬৫yrs  Y/O  !!  \r\n\r\n hosp\tamb ... ৩৭.৫  ",
        "বুকে ব্যথা নেই, জ্ঞান আছে কি না জানি না।",
        "Hello,world...No  chest pain?? 37.5 1,000 10:30 65/70",
        "",
        "   ",
    ]
    for sample in samples:
        once = normalize_text(sample).normalized
        assert normalize_text(once).normalized == once

        expanded = normalize_text(sample, expand_abbreviations=True).normalized
        assert (
            normalize_text(expanded, expand_abbreviations=True).normalized == expanded
        )

        matching = normalize_for_matching(sample)
        assert normalize_for_matching(matching) == matching


def test_project_examples() -> None:
    """The three project example sentences normalize as expected."""
    bangla = "মিরপুর ১০ এ একজন ৬৫ বছরের মানুষ বুকে ব্যথা অনুভব করছেন এবং শ্বাস নিতে কষ্ট হচ্ছে।"
    banglish = "Mirpur 10 e ekjon 50 bochorer lok unconscious hoye geche."
    incomplete = "একজন মানুষ অসুস্থ, বিস্তারিত জানা নেই।"

    assert normalize_text(bangla).normalized == (
        "মিরপুর 10 এ একজন 65 বছরের মানুষ বুকে ব্যথা অনুভব করছেন এবং শ্বাস নিতে কষ্ট হচ্ছে।"
    )
    assert normalize_for_matching(bangla) == normalize_text(bangla).normalized
    assert normalize_text(banglish).normalized == banglish
    assert normalize_for_matching(banglish) == banglish.lower()
    assert normalize_text(incomplete).normalized == incomplete
    assert normalize_for_matching(incomplete) == incomplete


def test_location_aliases_with_different_nodes_stay_distinct() -> None:
    """No two aliases of different nodes collide after normalize_for_matching."""
    payload = json.loads(ALIASES_PATH.read_text(encoding="utf-8"))
    aliases: dict[str, str] = payload["aliases"]
    node_by_normalized: dict[str, str] = {}
    collisions: list[tuple[str, str, str]] = []
    for alias, node_id in aliases.items():
        normalized = normalize_for_matching(alias)
        existing = node_by_normalized.get(normalized)
        if existing is not None and existing != node_id:
            collisions.append((alias, existing, node_id))
        else:
            node_by_normalized[normalized] = node_id
    assert collisions == []
    assert len(node_by_normalized) > 1


def test_bangla_banglish_spelling_variants_are_preserved_deterministically() -> None:
    """Variant spellings stay distinct but normalize deterministically."""
    variants = [
        "buke betha",
        "buke byatha",
        "shash nite koshto",
        "shash nite kosto",
        "বুকে ব্যথা",
        "বুক ব্যথা",
        "pete byatha",
    ]
    for variant in variants:
        once = normalize_text(variant).normalized
        assert once == variant
        assert normalize_text(once).normalized == once
        assert normalize_for_matching(variant) == variant.lower()
    assert normalize_for_matching("Buke Betha") == "buke betha"
    assert normalize_for_matching("SHASH NITE KOSTO") == "shash nite kosto"


def test_mixed_bangla_banglish_digits_and_punctuation_round_trip() -> None:
    """Mixed-script emergency text preserves meaning while canonicalizing tokens."""
    raw = "বয়স ২৫ বছর, shash nite koshto?? Mirpur-10..."
    normalized = normalize_text(raw).normalized
    assert normalized == "বয়স 25 বছর, shash nite koshto? Mirpur-10..."
    assert normalize_text(normalized).normalized == normalized


def test_expanded_abbreviations_in_context_preserve_negation() -> None:
    """Abbreviation expansion does not remove negation or uncertainty words."""
    raw = "65yrs old, not unconscious, no difficulty breathing, hosp needed"
    normalized = normalize_text(raw, expand_abbreviations=True).normalized
    assert "65 years old" in normalized
    assert "not unconscious" in normalized
    assert "no difficulty breathing" in normalized
    assert "hospital needed" in normalized
    assert "65yrs" not in normalized


def test_normalize_for_matching_handles_nfc_and_whitespace_variants() -> None:
    """Composed/decomposed Bangla forms and stray whitespace match identically."""
    composed = "মিরপুর ১০"
    decomposed = "\u09ae\u09bf\u09b0\u09aa\u09c1\u09b0 \u09e7\u09e6"
    assert normalize_for_matching(composed) == normalize_for_matching(decomposed)
    noisy = "  Mirpur   10  "
    assert normalize_for_matching(noisy) == "mirpur 10"

