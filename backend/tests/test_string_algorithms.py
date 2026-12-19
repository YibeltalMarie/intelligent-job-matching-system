import re

from hypothesis import given, settings
from hypothesis import strategies as st

from app.algorithms import (
    AhoCorasick,
    Tracer,
    bounded_edit_distance,
    edit_distance,
    edit_distance_with_trace,
    fingerprints,
    jaccard,
    kmp_search,
    lcp_array,
    longest_common_substring,
    prefix_function,
    rabin_karp_search,
    suffix_array,
)

small_text = st.text(alphabet="abc", max_size=40)
small_pattern = st.text(alphabet="abc", min_size=1, max_size=4)


def naive_find_all(text: str, pattern: str) -> list[int]:
    return [i for i in range(len(text) - len(pattern) + 1) if text[i : i + len(pattern)] == pattern]


# ---------------------------------------------------------------- Aho-Corasick
def test_aho_corasick_classic_overlapping_patterns():
    ac = AhoCorasick(["he", "she", "his", "hers"])
    found = {(m.pattern, m.start) for m in ac.search("ushers")}
    assert found == {("she", 1), ("he", 2), ("hers", 2)}


def test_aho_corasick_prefix_patterns_and_empty_text():
    ac = AhoCorasick(["a", "ab", "abc"])
    assert {(m.pattern, m.start) for m in ac.search("abc")} == {("a", 0), ("ab", 0), ("abc", 0)}
    assert ac.search("") == []


@settings(max_examples=200)
@given(small_text, st.lists(small_pattern, min_size=1, max_size=6, unique=True))
def test_aho_corasick_matches_naive_search(text, patterns):
    ac = AhoCorasick(patterns)
    got = sorted((m.pattern, m.start) for m in ac.search(text))
    expected = sorted((p, i) for p in patterns for i in naive_find_all(text, p))
    assert got == expected


def test_aho_corasick_emits_trace_events():
    tracer = Tracer()
    AhoCorasick(["he", "she"], tracer=tracer).search("she", tracer=tracer)
    kinds = {e["kind"] for e in tracer.events}
    assert {"insert", "fail_link", "step", "match"} <= kinds
    assert tracer.counters["matches"] == 2


# ----------------------------------------------------------------- KMP and RK
def test_prefix_function_known_value():
    assert prefix_function("abacaba") == [0, 0, 1, 0, 1, 2, 3]


@settings(max_examples=200)
@given(small_text, small_pattern)
def test_kmp_matches_regex(text, pattern):
    expected = [m.start() for m in re.finditer(f"(?={re.escape(pattern)})", text)]
    assert kmp_search(text, pattern) == expected


@settings(max_examples=200)
@given(small_text, small_pattern)
def test_rabin_karp_matches_naive_even_with_tiny_modulus(text, pattern):
    assert rabin_karp_search(text, pattern) == naive_find_all(text, pattern)
    # modulus 7 forces many spurious hits; results must still be exact
    assert rabin_karp_search(text, pattern, modulus=7) == naive_find_all(text, pattern)


def test_fingerprint_similarity():
    a = ["python", "developer", "with", "django", "and", "postgres", "experience", "in", "production"]
    b = ["python", "developer", "with", "django", "and", "postgres", "experience", "in", "banking"]
    c = ["nurse", "with", "ten", "years", "of", "clinical", "experience", "in", "public", "hospitals"]
    assert jaccard(fingerprints(a, 3), fingerprints(b, 3)) > 0.5
    assert jaccard(fingerprints(a, 3), fingerprints(c, 3)) == 0


# --------------------------------------------------------------- edit distance
def brute_edit(a: str, b: str) -> int:
    if not a:
        return len(b)
    if not b:
        return len(a)
    return min(
        brute_edit(a[1:], b) + 1,
        brute_edit(a, b[1:]) + 1,
        brute_edit(a[1:], b[1:]) + (a[0] != b[0]),
    )


def test_edit_distance_known_values():
    assert edit_distance("kitten", "sitting") == 3
    assert edit_distance("", "abc") == 3
    assert edit_distance("same", "same") == 0
    assert edit_distance("javscript", "javascript") == 1


@settings(max_examples=150)
@given(st.text(alphabet="abc", max_size=6), st.text(alphabet="abc", max_size=6))
def test_edit_distance_matches_brute_force(a, b):
    expected = brute_edit(a, b)
    assert edit_distance(a, b) == expected
    assert edit_distance_with_trace(a, b)[0] == expected
    for limit in range(0, 4):
        bounded = bounded_edit_distance(a, b, limit)
        assert bounded == (expected if expected <= limit else limit + 1)


# ---------------------------------------------------------------- suffix array
@settings(max_examples=150)
@given(st.text(alphabet="ab$", max_size=30))
def test_suffix_array_matches_naive(s):
    assert suffix_array(s) == sorted(range(len(s)), key=lambda i: s[i:])


def test_lcp_on_repeated_characters():
    s = "aaaa"
    sa = suffix_array(s)
    assert sa == [3, 2, 1, 0]
    assert lcp_array(s, sa) == [0, 1, 2, 3]


def brute_lcs_length(a: str, b: str) -> int:
    best = 0
    for i in range(len(a)):
        for j in range(i + 1, len(a) + 1):
            if a[i:j] in b:
                best = max(best, j - i)
    return best


@settings(max_examples=150)
@given(st.text(alphabet="abc", max_size=15), st.text(alphabet="abc", max_size=15))
def test_longest_common_substring(a, b):
    result = longest_common_substring(a, b)
    assert len(result) == brute_lcs_length(a, b)
    assert result in a and result in b
