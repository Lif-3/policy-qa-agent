from qa.retrieve import Index, load_chunks


def test_every_section_becomes_a_chunk_with_a_stable_id():
    ids = [c.id for c in load_chunks()]
    assert len(ids) == len(set(ids)) == 27
    assert "leave#sick-leave" in ids and "expenses#approval-limits" in ids


def test_search_ranks_the_right_section_first():
    idx = Index(load_chunks())
    assert idx.search("how many sick days")[0][0].id == "leave#sick-leave"
    assert idx.search("hotel limit per night")[0][0].id == "expenses#hotels"


def test_unrelated_words_find_nothing():
    assert Index(load_chunks()).search("zebra quantum") == []
