import pandas as pd
from aig.segment import load_sentences

def test_load_sentences_sample(tmp_path):
    d = tmp_path / "t"
    d.mkdir()
    (d / "EP1.txt").write_text("Hello world. This is a test!", encoding="utf-8")
    df = load_sentences(str(d))
    assert len(df) == 2
    assert df.iloc[0]["text"].lower().startswith("hello")