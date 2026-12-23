import pytest

import agent.search_index as si


def test_chunk_splits_markdown_sections():
    passages = si._chunk(si._RULES, "rule")
    titles = [p["title"] for p in passages]
    # rules.md has these '## ' sections (derived from the file, not our code).
    assert "Возврат" in titles
    assert "Сертификат" in titles
    assert "Кто спрашивает" in titles
    for p in passages:
        assert p["kind"] == "rule"
        assert p["text"].strip()


def test_corpus_has_course_and_rule_passages():
    kinds = {p["kind"] for p in si._PASSAGES}
    assert kinds == {"course", "rule"}
    assert any(p["title"] == "Docker и Kubernetes" for p in si._PASSAGES)
    assert any(p["title"] == "Возврат" for p in si._PASSAGES)


def test_search_returns_ok_and_passages():
    res = si.search("возврат денег")
    assert res["ok"] is True
    assert res["rules_and_courses"], "expected at least one passage"
    assert any("Возврат" in s for s in res["rules_and_courses"])


def test_search_ranks_correct_course_first():
    res = si.search("Docker Kubernetes контейнеры")
    top = res["rules_and_courses"][0]
    assert "Docker" in top


def test_search_empty_query_is_safe():
    res = si.search("")
    assert res["ok"] is True
    assert res["courses"] == []
    assert res["rules_and_courses"] == []


def test_tfidf_embedder_is_deterministic():
    e1 = si.TfidfEmbedder(si._PASSAGES)
    e2 = si.TfidfEmbedder(si._PASSAGES)
    texts = ["возврат денег", "Docker Kubernetes"]
    assert e1.embed(texts) == e2.embed(texts)


def test_cosine_handles_dict_and_list_vectors():
    assert si._cosine({"a": 1.0, "b": 2.0}, {"a": 1.0, "b": 2.0}) == pytest.approx(1.0)
    assert si._cosine([1.0, 2.0], [1.0, 2.0]) == pytest.approx(1.0)
    assert si._cosine({"a": 1.0}, {"b": 1.0}) == 0.0
    assert si._cosine([1.0, 0.0], [0.0, 1.0]) == 0.0
    # A positional dict (integer keys) aligns with a list vector.
    assert si._cosine({0: 1.0, 1: 2.0}, [1.0, 2.0]) == pytest.approx(1.0)
