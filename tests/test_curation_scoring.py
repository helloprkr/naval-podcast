"""
Test suite for curation scoring functionality.

Tests the curation module functions including scoring clips, greedy diverse selection,
and handling of source_id/target_id edge schemas.
"""

import pytest
import pandas as pd
import numpy as np
from unittest.mock import patch
from src.aig.curation import (
    score_clips, 
    greedy_diverse_pick, 
    curate_clips, 
    _flesch_reading_ease,
    _calculate_specificity
)


@pytest.fixture
def sample_clips():
    """Sample clips DataFrame for testing."""
    return pd.DataFrame({
        'quote': [
            'Leverage is force multiplication. You want to be on the applied side of it.',
            'Specific knowledge is knowledge that cannot be trained.',
            'Read what you love until you love to read.',
            'The internet enables permissionless leverage.',
            'Wealth is assets that earn while you sleep.'
        ],
        'idea_id': ['leverage', 'specific_knowledge', 'reading', 'internet', 'wealth'],
        'start_s': [10.0, 25.0, 45.0, 60.0, 80.0],
        'end_s': [20.0, 35.0, 50.0, 75.0, 95.0],
        'episode_id': ['ep1', 'ep1', 'ep2', 'ep1', 'ep2']
    })


@pytest.fixture
def sample_ideas():
    """Sample ideas DataFrame for testing."""
    return pd.DataFrame({
        'idea_id': ['leverage', 'specific_knowledge', 'reading', 'internet', 'wealth'],
        'label': ['Leverage', 'Specific Knowledge', 'Reading', 'Internet', 'Wealth'],
        'degree_centrality': [0.8, 0.6, 0.4, 0.7, 0.9],
        'pmi_mean': [2.5, 2.0, 1.5, 2.2, 3.0],
        'count': [50, 30, 20, 40, 60]
    })


@pytest.fixture
def sample_edges():
    """Sample edges DataFrame for testing."""
    return pd.DataFrame({
        'source_id': ['leverage', 'leverage', 'wealth', 'internet', 'specific_knowledge'],
        'target_id': ['wealth', 'internet', 'specific_knowledge', 'reading', 'reading'],
        'pmi': [3.5, 2.8, 2.1, 1.9, 1.6],
        'weight': [25, 20, 15, 12, 10]
    })


@pytest.fixture
def sample_edges_old_schema():
    """Sample edges DataFrame with old source/target schema."""
    return pd.DataFrame({
        'source': ['leverage', 'leverage', 'wealth', 'internet', 'specific_knowledge'],
        'target': ['wealth', 'internet', 'specific_knowledge', 'reading', 'reading'],
        'pmi': [3.5, 2.8, 2.1, 1.9, 1.6],
        'weight': [25, 20, 15, 12, 10]
    })


@pytest.fixture
def seed_ideas():
    """Sample seed idea IDs for testing."""
    return ['leverage', 'wealth']


class TestFleschReadingEase:
    """Test the Flesch Reading Ease calculation."""
    
    def test_simple_text(self):
        """Test basic Flesch score calculation."""
        text = "The cat sat on the mat."
        score = _flesch_reading_ease(text)
        
        # Should be a reasonable score (0-100)
        assert 0 <= score <= 100
        assert isinstance(score, float)
    
    def test_complex_text(self):
        """Test with more complex text."""
        complex_text = "The implementation of sophisticated algorithms requires comprehensive understanding."
        simple_text = "The cat ran fast."
        
        complex_score = _flesch_reading_ease(complex_text)
        simple_score = _flesch_reading_ease(simple_text)
        
        # Simple text should score higher (easier to read)
        assert simple_score > complex_score
    
    def test_empty_text(self):
        """Test with empty text."""
        score = _flesch_reading_ease("")
        assert score == 0.0
    
    def test_single_word(self):
        """Test with single word."""
        score = _flesch_reading_ease("word")
        assert 0 <= score <= 100
    
    def test_no_sentences(self):
        """Test with text that has no sentence delimiters."""
        score = _flesch_reading_ease("just some words here")
        assert 0 <= score <= 100


class TestCalculateSpecificity:
    """Test the TF-IDF specificity calculation."""
    
    def test_basic_specificity(self, sample_clips):
        """Test basic specificity calculation."""
        specificity = _calculate_specificity(sample_clips)
        
        assert len(specificity) == len(sample_clips)
        assert all(0 <= score <= 1 for score in specificity)
        assert isinstance(specificity, pd.Series)
    
    def test_empty_clips(self):
        """Test with empty clips DataFrame."""
        empty_clips = pd.DataFrame({'quote': []})
        specificity = _calculate_specificity(empty_clips)
        
        assert len(specificity) == 0
        assert isinstance(specificity, pd.Series)
    
    def test_single_clip(self):
        """Test with single clip."""
        single_clip = pd.DataFrame({
            'quote': ['This is a test quote about leverage and wealth.']
        })
        specificity = _calculate_specificity(single_clip)
        
        assert len(specificity) == 1
        assert 0 <= specificity.iloc[0] <= 1
    
    def test_duplicate_quotes(self):
        """Test with duplicate quotes."""
        duplicate_clips = pd.DataFrame({
            'quote': ['Same quote', 'Same quote', 'Different quote']
        })
        specificity = _calculate_specificity(duplicate_clips)
        
        assert len(specificity) == 3
        # First two should have similar (low) specificity
        assert abs(specificity.iloc[0] - specificity.iloc[1]) < 0.1


class TestScoreClips:
    """Test the main clip scoring function."""
    
    def test_basic_scoring(self, sample_clips, sample_ideas, sample_edges, seed_ideas):
        """Test basic clip scoring functionality."""
        scored = score_clips(sample_clips, sample_ideas, sample_edges, seed_ideas)
        
        # Should have all original columns plus score components
        assert len(scored) == len(sample_clips)
        assert 'score' in scored.columns
        assert 'readability' in scored.columns
        assert 'specificity' in scored.columns
        assert 'proximity' in scored.columns
        assert 'centrality' in scored.columns
        assert 'length_score' in scored.columns
        
        # Scores should be normalized (0-1 range)
        assert all(0 <= score <= 1 for score in scored['readability'])
        assert all(0 <= score <= 1 for score in scored['proximity'])
        assert all(0 <= score <= 1 for score in scored['length_score'])
        
        # Should be sorted by score descending
        assert scored['score'].is_monotonic_decreasing
    
    def test_old_edge_schema_handling(self, sample_clips, sample_ideas, sample_edges_old_schema, seed_ideas):
        """Test that old edge schema (source/target) is handled correctly."""
        scored = score_clips(sample_clips, sample_ideas, sample_edges_old_schema, seed_ideas)
        
        # Should work the same as with new schema
        assert len(scored) == len(sample_clips)
        assert 'score' in scored.columns
        assert 'proximity' in scored.columns
    
    def test_empty_clips(self, sample_ideas, sample_edges, seed_ideas):
        """Test with empty clips DataFrame."""
        empty_clips = pd.DataFrame()
        scored = score_clips(empty_clips, sample_ideas, sample_edges, seed_ideas)
        
        assert scored.empty
    
    def test_custom_weights(self, sample_clips, sample_ideas, sample_edges, seed_ideas):
        """Test with custom scoring weights."""
        custom_weights = {
            'readability': 0.5,
            'specificity': 0.2,
            'proximity': 0.2,
            'centrality': 0.05,
            'length': 0.05
        }
        
        scored = score_clips(sample_clips, sample_ideas, sample_edges, seed_ideas, custom_weights)
        
        # Should still work with custom weights
        assert len(scored) == len(sample_clips)
        assert 'score' in scored.columns
    
    def test_proximity_scoring_direct_match(self, sample_clips, sample_ideas, sample_edges):
        """Test proximity scoring when clip idea matches seed."""
        # Use seed that directly matches one of the clip ideas
        seed_ideas = ['leverage']
        scored = score_clips(sample_clips, sample_ideas, sample_edges, seed_ideas)
        
        # Clip with idea_id 'leverage' should have proximity = 1.0
        leverage_clip = scored[scored['idea_id'] == 'leverage']
        assert not leverage_clip.empty
        assert leverage_clip['proximity'].iloc[0] == 1.0
    
    def test_proximity_scoring_via_edges(self, sample_clips, sample_ideas, sample_edges):
        """Test proximity scoring via edge connections."""
        # Use seed that connects to other ideas via edges
        seed_ideas = ['leverage']  # Has edges to 'wealth' and 'internet'
        scored = score_clips(sample_clips, sample_ideas, sample_edges, seed_ideas)
        
        # Ideas connected to leverage should have proximity > 0
        wealth_clip = scored[scored['idea_id'] == 'wealth']
        internet_clip = scored[scored['idea_id'] == 'internet']
        
        assert not wealth_clip.empty
        assert not internet_clip.empty
        assert wealth_clip['proximity'].iloc[0] > 0
        assert internet_clip['proximity'].iloc[0] > 0
    
    def test_length_scoring(self, sample_clips, sample_ideas, sample_edges, seed_ideas):
        """Test length scoring logic."""
        scored = score_clips(sample_clips, sample_ideas, sample_edges, seed_ideas)
        
        # Check length scores based on duration
        for _, clip in scored.iterrows():
            duration = clip['end_s'] - clip['start_s']
            length_score = clip['length_score']
            
            if 10 <= duration <= 30:
                assert length_score == 1.0
            elif 5 <= duration <= 60:
                assert length_score == 0.7
            else:
                assert length_score == 0.3
    
    def test_centrality_mapping(self, sample_clips, sample_ideas, sample_edges, seed_ideas):
        """Test that centrality scores are properly mapped from ideas."""
        scored = score_clips(sample_clips, sample_ideas, sample_edges, seed_ideas)
        
        # Check that centrality values match ideas DataFrame
        ideas_centrality = sample_ideas.set_index('idea_id')['degree_centrality'].to_dict()
        
        for _, clip in scored.iterrows():
            expected_centrality = ideas_centrality[clip['idea_id']]
            assert clip['centrality'] == expected_centrality


class TestGreedyDiversePick:
    """Test the greedy diverse selection algorithm."""
    
    def test_basic_selection(self, sample_clips, sample_ideas, sample_edges, seed_ideas):
        """Test basic diverse selection."""
        scored = score_clips(sample_clips, sample_ideas, sample_edges, seed_ideas)
        picks = greedy_diverse_pick(scored, k=3)
        
        assert len(picks) <= 3
        assert not picks.empty
        
        # Should be a subset of the original clips
        assert set(picks['idea_id']).issubset(set(scored['idea_id']))
    
    def test_episode_diversity(self, sample_clips, sample_ideas, sample_edges, seed_ideas):
        """Test that episode diversity is enforced."""
        scored = score_clips(sample_clips, sample_ideas, sample_edges, seed_ideas)
        picks = greedy_diverse_pick(scored, k=3, episode_diversity=True)
        
        # Should try to pick from different episodes when possible
        episode_counts = picks['episode_id'].value_counts()
        
        # If we have multiple episodes available, should spread picks
        unique_episodes = scored['episode_id'].nunique()
        if unique_episodes > 1:
            assert len(episode_counts) > 1 or len(picks) <= unique_episodes
    
    def test_time_gap_enforcement(self, sample_clips, sample_ideas, sample_edges, seed_ideas):
        """Test that minimum time gap is enforced."""
        # Create clips with overlapping times in same episode
        overlapping_clips = pd.DataFrame({
            'quote': ['First quote', 'Second quote', 'Third quote'],
            'idea_id': ['idea1', 'idea2', 'idea3'],
            'start_s': [10.0, 15.0, 40.0],  # Second clip overlaps with first
            'end_s': [20.0, 25.0, 50.0],
            'episode_id': ['ep1', 'ep1', 'ep1'],
            'score': [0.9, 0.8, 0.7]  # Pre-scored for testing
        })
        
        picks = greedy_diverse_pick(overlapping_clips, k=3, min_time_gap=30.0)
        
        # Should enforce time gap
        if len(picks) > 1:
            # Check that selected clips have sufficient gap
            ep1_clips = picks[picks['episode_id'] == 'ep1']
            if len(ep1_clips) > 1:
                times = list(zip(ep1_clips['start_s'], ep1_clips['end_s']))
                for i in range(len(times) - 1):
                    for j in range(i + 1, len(times)):
                        gap = min(abs(times[i][0] - times[j][1]), abs(times[j][0] - times[i][1]))
                        assert gap >= 30.0
    
    def test_k_larger_than_available(self, sample_clips, sample_ideas, sample_edges, seed_ideas):
        """Test when k is larger than available clips."""
        scored = score_clips(sample_clips, sample_ideas, sample_edges, seed_ideas)
        picks = greedy_diverse_pick(scored, k=100)
        
        # Should return all available clips
        assert len(picks) == len(scored)
    
    def test_k_zero_or_negative(self, sample_clips, sample_ideas, sample_edges, seed_ideas):
        """Test with k=0 or negative k."""
        scored = score_clips(sample_clips, sample_ideas, sample_edges, seed_ideas)
        
        picks_zero = greedy_diverse_pick(scored, k=0)
        picks_negative = greedy_diverse_pick(scored, k=-1)
        
        assert picks_zero.empty
        assert picks_negative.empty
    
    def test_empty_input(self):
        """Test with empty scored clips."""
        empty_clips = pd.DataFrame()
        picks = greedy_diverse_pick(empty_clips, k=5)
        
        assert picks.empty
    
    def test_fallback_when_constraints_too_strict(self):
        """Test fallback to top k when constraints are too strict."""
        # Create clips that would all be filtered out by strict constraints
        constrained_clips = pd.DataFrame({
            'quote': ['Quote 1', 'Quote 2', 'Quote 3'],
            'idea_id': ['idea1', 'idea2', 'idea3'],
            'start_s': [10.0, 11.0, 12.0],  # All very close together
            'end_s': [15.0, 16.0, 17.0],
            'episode_id': ['ep1', 'ep1', 'ep1'],  # All same episode
            'score': [0.9, 0.8, 0.7]
        })
        
        picks = greedy_diverse_pick(constrained_clips, k=2, min_time_gap=100.0)
        
        # Should fall back to top k clips when constraints are too strict
        assert len(picks) > 0  # Should get something back


class TestCurateClips:
    """Test the main curation function."""
    
    def test_basic_curation(self, sample_clips, sample_ideas, sample_edges):
        """Test basic curation workflow."""
        scored, picks = curate_clips(
            sample_clips, sample_ideas, sample_edges, 
            seed="leverage", k=3
        )
        
        # Should return both scored clips and picks
        assert not scored.empty
        assert not picks.empty
        assert len(picks) <= 3
        
        # Picks should be a subset of scored
        assert set(picks['idea_id']).issubset(set(scored['idea_id']))
    
    def test_old_edge_schema_curation(self, sample_clips, sample_ideas, sample_edges_old_schema):
        """Test curation with old edge schema."""
        scored, picks = curate_clips(
            sample_clips, sample_ideas, sample_edges_old_schema,
            seed="leverage", k=3
        )
        
        # Should work the same as with new schema
        assert not scored.empty
        assert not picks.empty
    
    def test_seed_not_found_fallback(self, sample_clips, sample_ideas, sample_edges):
        """Test fallback when seed idea is not found."""
        scored, picks = curate_clips(
            sample_clips, sample_ideas, sample_edges,
            seed="nonexistent_idea", k=3
        )
        
        # Should fall back to most central ideas
        assert not scored.empty
        assert not picks.empty
    
    def test_custom_weights_curation(self, sample_clips, sample_ideas, sample_edges):
        """Test curation with custom weights."""
        custom_weights = {
            'readability': 0.4,
            'specificity': 0.3,
            'proximity': 0.1,
            'centrality': 0.1,
            'length': 0.1
        }
        
        scored, picks = curate_clips(
            sample_clips, sample_ideas, sample_edges,
            seed="leverage", k=2, weights=custom_weights
        )
        
        assert not scored.empty
        assert not picks.empty
    
    def test_different_k_values(self, sample_clips, sample_ideas, sample_edges):
        """Test curation with different k values."""
        # Test k=1
        scored1, picks1 = curate_clips(
            sample_clips, sample_ideas, sample_edges,
            seed="leverage", k=1
        )
        assert len(picks1) == 1
        
        # Test k=all
        scored_all, picks_all = curate_clips(
            sample_clips, sample_ideas, sample_edges,
            seed="leverage", k=len(sample_clips)
        )
        assert len(picks_all) == len(sample_clips)


class TestEdgeCasesAndIntegration:
    """Test edge cases and integration scenarios."""
    
    def test_missing_idea_centrality(self, sample_clips, sample_edges, seed_ideas):
        """Test handling when ideas DataFrame is missing centrality data."""
        incomplete_ideas = pd.DataFrame({
            'idea_id': ['leverage', 'specific_knowledge', 'reading', 'internet', 'wealth'],
            'label': ['Leverage', 'Specific Knowledge', 'Reading', 'Internet', 'Wealth']
            # Missing degree_centrality column
        })
        
        # Should handle missing centrality gracefully
        scored = score_clips(sample_clips, incomplete_ideas, sample_edges, seed_ideas)
        
        # Centrality scores should be 0 (fillna default)
        assert all(scored['centrality'] == 0)
    
    def test_clips_with_missing_episodes(self, sample_ideas, sample_edges, seed_ideas):
        """Test clips with missing episode information."""
        clips_missing_episodes = pd.DataFrame({
            'quote': ['Quote 1', 'Quote 2'],
            'idea_id': ['leverage', 'wealth'],
            'start_s': [10.0, 20.0],
            'end_s': [15.0, 25.0],
            'episode_id': [None, 'ep1']  # One missing episode
        })
        
        scored = score_clips(clips_missing_episodes, sample_ideas, sample_edges, seed_ideas)
        picks = greedy_diverse_pick(scored, k=2)
        
        # Should handle None episode_id gracefully
        assert not scored.empty
        assert not picks.empty
    
    def test_very_high_pmi_values(self, sample_clips, sample_ideas, seed_ideas):
        """Test with unusually high PMI values."""
        high_pmi_edges = pd.DataFrame({
            'source_id': ['leverage', 'wealth'],
            'target_id': ['wealth', 'leverage'],
            'pmi': [10.0, 15.0],  # Very high PMI values
            'weight': [100, 200]
        })
        
        scored = score_clips(sample_clips, sample_ideas, high_pmi_edges, seed_ideas)
        
        # Should normalize high PMI values appropriately
        assert all(0 <= score <= 1 for score in scored['proximity'])
    
    def test_negative_pmi_values(self, sample_clips, sample_ideas, seed_ideas):
        """Test with negative PMI values."""
        negative_pmi_edges = pd.DataFrame({
            'source_id': ['leverage', 'wealth'],
            'target_id': ['wealth', 'leverage'],
            'pmi': [-2.0, -1.5],  # Negative PMI values
            'weight': [5, 8]
        })
        
        scored = score_clips(sample_clips, sample_ideas, negative_pmi_edges, seed_ideas)
        
        # Should handle negative PMI values gracefully
        assert all(0 <= score <= 1 for score in scored['proximity'])
    
    @patch('src.aig.curation.TfidfVectorizer')
    def test_tfidf_failure_fallback(self, mock_vectorizer, sample_clips, sample_ideas, sample_edges, seed_ideas):
        """Test fallback when TF-IDF calculation fails."""
        # Make TfidfVectorizer raise an exception
        mock_vectorizer.side_effect = Exception("TF-IDF failed")
        
        scored = score_clips(sample_clips, sample_ideas, sample_edges, seed_ideas)
        
        # Should fall back to default specificity scores
        assert all(score == 0.5 for score in scored['specificity'])
    
    def test_unicode_text_handling(self, sample_ideas, sample_edges, seed_ideas):
        """Test handling of Unicode text in quotes."""
        unicode_clips = pd.DataFrame({
            'quote': [
                'Leverage is "force multiplication" - you want it.',
                'Specific knowledge cannot be trained - it is innate.',
                'Read what you love until you love to read.'
            ],
            'idea_id': ['leverage', 'specific_knowledge', 'reading'],
            'start_s': [10.0, 20.0, 30.0],
            'end_s': [15.0, 25.0, 35.0],
            'episode_id': ['ep1', 'ep1', 'ep2']
        })
        
        scored = score_clips(unicode_clips, sample_ideas, sample_edges, seed_ideas)
        
        # Should handle Unicode text without errors
        assert not scored.empty
        assert all(0 <= score <= 100 for score in scored['readability'] * 100)