from aig.utils import slugify_label, split_sentences

def test_slugify():
    assert slugify_label("Specific Knowledge!") == "specific-knowledge"

def test_split_sentences():
    sents = split_sentences("A. B? C!")
    assert len(sents) == 3