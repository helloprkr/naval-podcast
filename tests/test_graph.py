import pandas as pd
from aig.graph import compute_edges_and_scores

def test_edges_basic():
    sent_df = pd.DataFrame({
        "sid":[0,1,2,3],
        "episode_id":["E1","E1","E1","E1"],
        "start_s":[0,1,2,3],
        "end_s":[0,1,2,3],
        "text":["a","b","a","b"],
        "idea_id":["ia","ib","ia","ib"]
    })
    ideas_df = pd.DataFrame({
        "idea_id":["ia","ib"],
        "label":["a","b"],
        "rep_quote":["a","b"],
        "episodes":["E1","E1"],
        "first_seen":["2020-01-01","2020-01-01"],
        "last_seen":["2020-01-01","2020-01-01"],
    })
    edges_df, ideas_scored = compute_edges_and_scores(sent_df, ideas_df, window=1)
    assert not edges_df.empty
    assert set(edges_df.columns) == {"source_id","target_id","weight","pmi","evidence_examples"}