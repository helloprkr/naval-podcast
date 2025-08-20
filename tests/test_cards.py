"""
Test suite for concept card generation functionality.

Tests the cards module functions including summary extraction, neighbor relationships,
alias finding, timeline generation, and complete concept card building.
"""

import pytest
import pandas as pd
import networkx as nx
from unittest.mock import patch, MagicMock
from src.aig.cards import (
    build_concept_card,
    batch_build_cards,
    _extract_summary_sentences,
    _find_neighbor_relationships,
    _find_aliases,
    _generate_timeline
)


@pytest.fixture
def sample_ideas():
    """Sample ideas DataFrame for testing."""
    return pd.DataFrame({
        'idea_id': ['leverage', 'wealth', 'specific_knowledge', 'reading', 'internet'],
        'label': ['Leverage', 'Wealth', 'Specific Knowledge', 'Reading', 'Internet'],
        'degree_centrality': [0.9, 0.8, 0.6, 0.4, 0.7],
        'pmi_mean': [3.0, 2.8, 2.0, 1.5, 2.2],
        'count': [60, 50, 30, 20, 40],
        'rep_quote': [
            'Leverage is force multiplication.',
            'Wealth is assets that earn while you sleep.',
            'Specific knowledge cannot be trained.',
            'Read what you love until you love to read.',
            'The internet enables permissionless leverage.'
        ]
    })


@pytest.fixture
def sample_clips():
    """Sample clips DataFrame for testing."""
    return pd.DataFrame({
        'idea_id': [
            'leverage', 'leverage', 'leverage',
            'wealth', 'wealth',
            'specific_knowledge', 'specific_knowledge',
            'reading',
            'internet'
        ],
        'quote': [
            'Leverage is force multiplication. You want to be on the applied side of it.',
            'There are three types of leverage: labor, capital, and code.',
            'Seek wealth through leverage, not just hard work.',
            'Wealth is assets that earn while you sleep.',
            'Building wealth requires both leverage and specific knowledge.',
            'Specific knowledge is knowledge that cannot be trained.',
            'You cannot be replaced if you have specific knowledge.',
            'Read what you love until you love to read.',
            'The internet enables permissionless leverage for everyone.'
        ],
        'episode_id': ['ep1', 'ep2', 'ep3', 'ep1', 'ep2', 'ep1', 'ep3', 'ep2', 'ep1'],
        'start_s': [10.0, 25.0, 45.0, 60.0, 80.0, 100.0, 120.0, 140.0, 160.0],
        'end_s': [20.0, 35.0, 50.0, 70.0, 90.0, 110.0, 130.0, 145.0, 170.0]
    })


@pytest.fixture
def sample_edges():
    """Sample edges DataFrame for testing."""
    return pd.DataFrame({
        'source_id': [
            'leverage', 'leverage', 'wealth', 'wealth', 
            'specific_knowledge', 'internet', 'reading'
        ],
        'target_id': [
            'wealth', 'internet', 'specific_knowledge', 'leverage',
            'reading', 'leverage', 'specific_knowledge'
        ],
        'pmi': [3.5, 2.8, 2.1, 3.5, 1.6, 2.8, 1.2],
        'weight': [25, 20, 15, 25, 10, 20, 8]
    })


@pytest.fixture
def sample_graph(sample_edges):
    """Sample NetworkX graph for testing."""
    G = nx.Graph()
    
    for _, edge in sample_edges.iterrows():
        G.add_edge(
            edge['source_id'], 
            edge['target_id'],
            pmi=edge['pmi'],
            weight=edge['weight']
        )
    
    return G


class TestExtractSummarySentences:
    """Test summary sentence extraction."""
    
    def test_basic_summary_extraction(self, sample_clips):
        """Test basic summary extraction from clips."""
        summary = _extract_summary_sentences(sample_clips, 'leverage', n=3)
        
        assert isinstance(summary, str)
        assert len(summary) > 0
        assert len(summary) <= 400
        
        # Should contain content related to leverage
        assert 'leverage' in summary.lower()
    
    def test_few_clips_concatenation(self, sample_clips):
        """Test that few clips are just concatenated."""
        # Test with idea that has only one clip
        summary = _extract_summary_sentences(sample_clips, 'reading', n=5)
        
        assert isinstance(summary, str)
        assert 'Read what you love' in summary
    
    def test_no_clips_available(self, sample_clips):
        """Test handling when no clips available for idea."""
        summary = _extract_summary_sentences(sample_clips, 'nonexistent_idea', n=3)
        
        assert summary == "No clips available for this concept."
    
    def test_empty_clips_dataframe(self):
        """Test with empty clips DataFrame."""
        empty_clips = pd.DataFrame({'idea_id': [], 'quote': []})
        summary = _extract_summary_sentences(empty_clips, 'any_idea', n=3)
        
        assert summary == "No clips available for this concept."
    
    def test_summary_truncation(self, sample_clips):
        """Test that long summaries are truncated to 400 chars."""
        # Create very long quotes
        long_clips = pd.DataFrame({
            'idea_id': ['test_idea'] * 5,
            'quote': [
                'This is a very long quote that goes on and on about various topics and contains many words and sentences that would make the summary quite lengthy when concatenated together with other similar quotes.'
            ] * 5
        })
        
        summary = _extract_summary_sentences(long_clips, 'test_idea', n=5)
        
        assert len(summary) <= 400
        if len(summary) == 400:
            assert summary.endswith('...')
    
    @patch('src.aig.cards.TfidfVectorizer')
    def test_tfidf_failure_fallback(self, mock_vectorizer, sample_clips):
        """Test fallback when TF-IDF fails."""
        # Make TfidfVectorizer raise an exception
        mock_vectorizer.side_effect = Exception("TF-IDF failed")
        
        summary = _extract_summary_sentences(sample_clips, 'leverage', n=2)
        
        # Should fall back to first n quotes
        assert isinstance(summary, str)
        assert len(summary) > 0


class TestFindNeighborRelationships:
    """Test neighbor relationship finding."""
    
    def test_basic_relationship_finding(self, sample_ideas, sample_clips):
        """Test basic relationship finding between ideas."""
        relationship = _find_neighbor_relationships(
            'leverage', 'wealth', sample_ideas, sample_clips
        )
        
        assert isinstance(relationship, str)
        assert len(relationship) > 0
        
        # Should describe some kind of relationship
        assert any(word in relationship.lower() for word in ['both', 'relate', 'discuss'])
    
    def test_no_clips_for_ideas(self, sample_ideas):
        """Test when no clips available for the ideas."""
        empty_clips = pd.DataFrame({'idea_id': [], 'quote': []})
        relationship = _find_neighbor_relationships(
            'leverage', 'wealth', sample_ideas, empty_clips
        )
        
        assert relationship == "Related concept"
    
    def test_no_shared_ngrams(self, sample_ideas):
        """Test when ideas have no shared n-grams."""
        different_clips = pd.DataFrame({
            'idea_id': ['idea1', 'idea2'],
            'quote': [
                'Completely different topic about cats and dogs.',
                'Entirely separate subject regarding music and art.'
            ]
        })
        
        relationship = _find_neighbor_relationships(
            'idea1', 'idea2', sample_ideas, different_clips
        )
        
        # Should fall back to label-based description
        assert isinstance(relationship, str)
        assert len(relationship) > 0
    
    def test_shared_ngrams_description(self, sample_ideas, sample_clips):
        """Test description generation with shared n-grams."""
        relationship = _find_neighbor_relationships(
            'leverage', 'wealth', sample_ideas, sample_clips
        )
        
        # Should find some common ground between leverage and wealth clips
        assert isinstance(relationship, str)
        assert relationship != "Related concept"  # Should be more specific


class TestFindAliases:
    """Test alias finding functionality."""
    
    def test_basic_alias_finding(self, sample_ideas, sample_clips):
        """Test basic alias finding."""
        aliases = _find_aliases('leverage', sample_ideas, sample_clips)
        
        assert isinstance(aliases, list)
        assert len(aliases) <= 5  # Should limit to top 5
        
        # Aliases should be strings (labels)
        assert all(isinstance(alias, str) for alias in aliases)
    
    def test_similar_labels_detection(self, sample_clips):
        """Test detection of similar labels."""
        similar_ideas = pd.DataFrame({
            'idea_id': ['leverage1', 'leverage2', 'financial_leverage', 'other_idea'],
            'label': ['Leverage', 'Financial Leverage', 'Leverage Strategy', 'Completely Different'],
            'rep_quote': ['Quote 1', 'Quote 2', 'Quote 3', 'Quote 4']
        })
        
        aliases = _find_aliases('leverage1', similar_ideas, sample_clips)
        
        # Should find the similar leverage-related labels
        assert any('leverage' in alias.lower() for alias in aliases)
    
    def test_no_similar_ideas(self, sample_clips):
        """Test when no similar ideas exist."""
        dissimilar_ideas = pd.DataFrame({
            'idea_id': ['unique_idea', 'different_concept', 'another_topic'],
            'label': ['Unique Idea', 'Different Concept', 'Another Topic'],
            'rep_quote': ['Quote 1', 'Quote 2', 'Quote 3']
        })
        
        aliases = _find_aliases('unique_idea', dissimilar_ideas, sample_clips)
        
        # Should return empty list or very few results
        assert len(aliases) <= 1  # Might have some minor matches
    
    def test_threshold_sensitivity(self, sample_clips):
        """Test that threshold affects results."""
        test_ideas = pd.DataFrame({
            'idea_id': ['test1', 'test2', 'test3'],
            'label': ['Test Idea', 'Test Concept', 'Different Topic'],
            'rep_quote': ['Quote 1', 'Quote 2', 'Quote 3']
        })
        
        # With default threshold (0.7), should be strict
        aliases_strict = _find_aliases('test1', test_ideas, sample_clips, threshold=0.7)
        
        # With lower threshold (0.3), should be more permissive
        aliases_permissive = _find_aliases('test1', test_ideas, sample_clips, threshold=0.3)
        
        # Permissive should have same or more results
        assert len(aliases_permissive) >= len(aliases_strict)
    
    def test_self_exclusion(self, sample_ideas, sample_clips):
        """Test that idea doesn't include itself as alias."""
        aliases = _find_aliases('leverage', sample_ideas, sample_clips)
        
        # Should not include its own label
        assert 'Leverage' not in aliases


class TestGenerateTimeline:
    """Test timeline generation."""
    
    def test_basic_timeline_generation(self, sample_clips):
        """Test basic timeline generation."""
        timeline = _generate_timeline('leverage', sample_clips)
        
        assert isinstance(timeline, dict)
        assert 'first_seen' in timeline
        assert 'last_seen' in timeline
        assert 'count' in timeline
        
        # Should have correct count
        leverage_clips = sample_clips[sample_clips['idea_id'] == 'leverage']
        assert timeline['count'] == len(leverage_clips)
    
    def test_no_clips_timeline(self, sample_clips):
        """Test timeline when no clips exist for idea."""
        timeline = _generate_timeline('nonexistent_idea', sample_clips)
        
        assert timeline['first_seen'] == 'N/A'
        assert timeline['last_seen'] == 'N/A'
        assert timeline['count'] == 0
    
    def test_empty_clips_timeline(self):
        """Test timeline with empty clips DataFrame."""
        empty_clips = pd.DataFrame({'idea_id': [], 'episode_id': []})
        timeline = _generate_timeline('any_idea', empty_clips)
        
        assert timeline['first_seen'] == 'N/A'
        assert timeline['last_seen'] == 'N/A'
        assert timeline['count'] == 0
    
    def test_single_clip_timeline(self, sample_clips):
        """Test timeline with single clip."""
        single_clip_data = sample_clips[sample_clips['idea_id'] == 'reading']  # Has only one clip
        timeline = _generate_timeline('reading', single_clip_data)
        
        assert timeline['count'] == 1
        assert timeline['first_seen'] == timeline['last_seen']


class TestBuildConceptCard:
    """Test complete concept card building."""
    
    @patch('src.aig.cards.select_best_quotes')
    @patch('src.aig.cards.aggregate_idea_stance')
    def test_basic_concept_card_building(self, mock_stance, mock_quotes, sample_ideas, sample_edges, sample_clips, sample_graph):
        """Test basic concept card building."""
        # Mock the external dependencies
        mock_quotes.return_value = pd.DataFrame({
            'quote': ['Test quote 1', 'Test quote 2'],
            'episode_id': ['ep1', 'ep2'],
            'start_s': [10.0, 20.0],
            'end_s': [15.0, 25.0]
        })
        
        mock_stance.return_value = {
            'polarity_mean': 0.6,
            'certainty_mean': 0.8,
            'stance_category': 'positive',
            'confidence_level': 'high'
        }
        
        card = build_concept_card('leverage', sample_ideas, sample_edges, sample_clips, sample_graph)
        
        # Check structure
        assert isinstance(card, dict)
        assert 'idea_id' in card
        assert 'label' in card
        assert 'summary' in card
        assert 'quotes' in card
        assert 'neighbors' in card
        assert 'aliases' in card
        assert 'timeline' in card
        assert 'stance' in card
        
        # Check content
        assert card['idea_id'] == 'leverage'
        assert card['label'] == 'Leverage'
        assert isinstance(card['quotes'], list)
        assert isinstance(card['neighbors'], list)
        assert isinstance(card['aliases'], list)
        assert isinstance(card['timeline'], dict)
        assert isinstance(card['stance'], dict)
    
    def test_concept_card_with_label_lookup(self, sample_ideas, sample_edges, sample_clips, sample_graph):
        """Test concept card building with label instead of ID."""
        with patch('src.aig.cards.select_best_quotes') as mock_quotes, \
             patch('src.aig.cards.aggregate_idea_stance') as mock_stance, \
             patch('src.aig.cards._closest_label') as mock_closest:
            
            mock_closest.return_value = 'leverage'
            mock_quotes.return_value = pd.DataFrame()
            mock_stance.return_value = {
                'polarity_mean': 0.0, 'certainty_mean': 0.0,
                'stance_category': 'neutral', 'confidence_level': 'low'
            }
            
            card = build_concept_card('Leverage', sample_ideas, sample_edges, sample_clips, sample_graph)
            
            assert card['idea_id'] == 'leverage'
            assert card['label'] == 'Leverage'
    
    def test_nonexistent_idea_error(self, sample_ideas, sample_edges, sample_clips, sample_graph):
        """Test error handling for nonexistent idea."""
        with patch('src.aig.cards._closest_label') as mock_closest:
            mock_closest.return_value = 'nonexistent'
            
            card = build_concept_card('nonexistent', sample_ideas, sample_edges, sample_clips, sample_graph)
            
            assert 'error' in card
            assert 'not found' in card['error']
    
    def test_neighbor_relationships_in_card(self, sample_ideas, sample_edges, sample_clips, sample_graph):
        """Test that neighbor relationships are properly included."""
        with patch('src.aig.cards.select_best_quotes') as mock_quotes, \
             patch('src.aig.cards.aggregate_idea_stance') as mock_stance:
            
            mock_quotes.return_value = pd.DataFrame()
            mock_stance.return_value = {
                'polarity_mean': 0.0, 'certainty_mean': 0.0,
                'stance_category': 'neutral', 'confidence_level': 'low'
            }
            
            card = build_concept_card('leverage', sample_ideas, sample_edges, sample_clips, sample_graph)
            
            # Should have neighbors
            assert len(card['neighbors']) > 0
            
            # Each neighbor should have required fields
            for neighbor in card['neighbors']:
                assert 'label' in neighbor
                assert 'pmi' in neighbor
                assert 'relationship' in neighbor
    
    def test_quotes_formatting_in_card(self, sample_ideas, sample_edges, sample_clips, sample_graph):
        """Test that quotes are properly formatted in card."""
        with patch('src.aig.cards.select_best_quotes') as mock_quotes, \
             patch('src.aig.cards.aggregate_idea_stance') as mock_stance:
            
            mock_quotes.return_value = pd.DataFrame({
                'quote': ['Test quote'],
                'episode_id': ['ep1'],
                'start_s': [10.0],
                'end_s': [15.0]
            })
            
            mock_stance.return_value = {
                'polarity_mean': 0.0, 'certainty_mean': 0.0,
                'stance_category': 'neutral', 'confidence_level': 'low'
            }
            
            card = build_concept_card('leverage', sample_ideas, sample_edges, sample_clips, sample_graph)
            
            # Should have formatted quotes
            assert len(card['quotes']) > 0
            
            quote = card['quotes'][0]
            assert 'text' in quote
            assert 'episode_id' in quote
            assert 'start_s' in quote
            assert 'end_s' in quote
    
    def test_stance_formatting_in_card(self, sample_ideas, sample_edges, sample_clips, sample_graph):
        """Test that stance data is properly formatted."""
        with patch('src.aig.cards.select_best_quotes') as mock_quotes, \
             patch('src.aig.cards.aggregate_idea_stance') as mock_stance:
            
            mock_quotes.return_value = pd.DataFrame()
            mock_stance.return_value = {
                'polarity_mean': 0.123456,
                'certainty_mean': 0.789012,
                'stance_category': 'positive',
                'confidence_level': 'high'
            }
            
            card = build_concept_card('leverage', sample_ideas, sample_edges, sample_clips, sample_graph)
            
            stance = card['stance']
            assert stance['polarity'] == 0.12  # Rounded to 2 decimal places
            assert stance['certainty'] == 0.79  # Rounded to 2 decimal places
            assert stance['category'] == 'positive'
            assert stance['confidence'] == 'high'


class TestBatchBuildCards:
    """Test batch card building functionality."""
    
    @patch('src.aig.cards.build_concept_card')
    def test_basic_batch_building(self, mock_build_card, sample_ideas, sample_edges, sample_clips, sample_graph):
        """Test basic batch card building."""
        # Mock the card building function
        mock_build_card.return_value = {'test': 'card'}
        
        cards = batch_build_cards(sample_ideas, sample_edges, sample_clips, sample_graph, top_n=3)
        
        assert isinstance(cards, list)
        assert len(cards) == 3
        
        # Should have called build_concept_card for top 3 ideas by centrality
        assert mock_build_card.call_count == 3
    
    def test_top_n_selection(self, sample_ideas, sample_edges, sample_clips, sample_graph):
        """Test that top N ideas by centrality are selected."""
        with patch('src.aig.cards.build_concept_card') as mock_build_card:
            mock_build_card.return_value = {'test': 'card'}
            
            cards = batch_build_cards(sample_ideas, sample_edges, sample_clips, sample_graph, top_n=2)
            
            # Should build cards for top 2 ideas by centrality
            assert len(cards) == 2
            
            # Verify the correct ideas were selected (top by centrality)
            expected_top_ideas = sample_ideas.nlargest(2, 'degree_centrality')['idea_id'].tolist()
            
            called_idea_ids = [call[0][0] for call in mock_build_card.call_args_list]
            assert set(called_idea_ids) == set(expected_top_ideas)
    
    def test_top_n_larger_than_available(self, sample_ideas, sample_edges, sample_clips, sample_graph):
        """Test when top_n is larger than available ideas."""
        with patch('src.aig.cards.build_concept_card') as mock_build_card:
            mock_build_card.return_value = {'test': 'card'}
            
            cards = batch_build_cards(sample_ideas, sample_edges, sample_clips, sample_graph, top_n=100)
            
            # Should build cards for all available ideas
            assert len(cards) == len(sample_ideas)
    
    def test_empty_ideas_dataframe(self, sample_edges, sample_clips, sample_graph):
        """Test with empty ideas DataFrame."""
        empty_ideas = pd.DataFrame()
        
        cards = batch_build_cards(empty_ideas, sample_edges, sample_clips, sample_graph, top_n=5)
        
        assert isinstance(cards, list)
        assert len(cards) == 0


class TestEdgeCasesAndIntegration:
    """Test edge cases and integration scenarios."""
    
    def test_missing_graph_nodes(self, sample_ideas, sample_edges, sample_clips):
        """Test handling when graph is missing nodes."""
        # Create a graph missing some nodes
        incomplete_graph = nx.Graph()
        incomplete_graph.add_edge('leverage', 'wealth', pmi=3.5, weight=25)
        # Missing other nodes from sample_ideas
        
        with patch('src.aig.cards.select_best_quotes') as mock_quotes, \
             patch('src.aig.cards.aggregate_idea_stance') as mock_stance:
            
            mock_quotes.return_value = pd.DataFrame()
            mock_stance.return_value = {
                'polarity_mean': 0.0, 'certainty_mean': 0.0,
                'stance_category': 'neutral', 'confidence_level': 'low'
            }
            
            # Should handle missing nodes gracefully
            card = build_concept_card('specific_knowledge', sample_ideas, sample_edges, sample_clips, incomplete_graph)
            
            assert 'neighbors' in card
            assert len(card['neighbors']) == 0  # No neighbors if not in graph
    
    def test_unicode_handling_in_cards(self, sample_edges, sample_graph):
        """Test handling of Unicode characters in labels and quotes."""
        unicode_ideas = pd.DataFrame({
            'idea_id': ['unicode_idea'],
            'label': ['Leverage — Force Multiplication'],
            'degree_centrality': [0.8],
            'pmi_mean': [2.5],
            'count': [30],
            'rep_quote': ['Leverage is "force multiplication" — you want it.']
        })
        
        unicode_clips = pd.DataFrame({
            'idea_id': ['unicode_idea'],
            'quote': ['Leverage is "force multiplication" — you want it.'],
            'episode_id': ['ep1'],
            'start_s': [10.0],
            'end_s': [20.0]
        })
        
        with patch('src.aig.cards.select_best_quotes') as mock_quotes, \
             patch('src.aig.cards.aggregate_idea_stance') as mock_stance:
            
            mock_quotes.return_value = pd.DataFrame()
            mock_stance.return_value = {
                'polarity_mean': 0.0, 'certainty_mean': 0.0,
                'stance_category': 'neutral', 'confidence_level': 'low'
            }
            
            card = build_concept_card('unicode_idea', unicode_ideas, sample_edges, unicode_clips, sample_graph)
            
            # Should handle Unicode without errors
            assert card['label'] == 'Leverage — Force Multiplication'
            assert 'summary' in card
    
    def test_very_long_summary_truncation(self, sample_ideas, sample_edges, sample_graph):
        """Test that very long summaries are properly truncated."""
        long_clips = pd.DataFrame({
            'idea_id': ['test_idea'] * 10,
            'quote': [
                'This is a very long quote that contains many words and goes on for quite some time discussing various aspects of the topic in great detail with lots of explanatory content that would make any summary extremely lengthy when combined with other similar quotes.'
            ] * 10,
            'episode_id': ['ep1'] * 10,
            'start_s': list(range(0, 100, 10)),
            'end_s': list(range(10, 110, 10))
        })
        
        long_ideas = pd.DataFrame({
            'idea_id': ['test_idea'],
            'label': ['Test Idea'],
            'degree_centrality': [0.5],
            'pmi_mean': [2.0],
            'count': [10],
            'rep_quote': ['Test quote']
        })
        
        with patch('src.aig.cards.select_best_quotes') as mock_quotes, \
             patch('src.aig.cards.aggregate_idea_stance') as mock_stance:
            
            mock_quotes.return_value = pd.DataFrame()
            mock_stance.return_value = {
                'polarity_mean': 0.0, 'certainty_mean': 0.0,
                'stance_category': 'neutral', 'confidence_level': 'low'
            }
            
            card = build_concept_card('test_idea', long_ideas, sample_edges, long_clips, sample_graph)
            
            # Summary should be truncated to 400 chars
            assert len(card['summary']) <= 400
    
    def test_missing_optional_columns_handling(self, sample_edges, sample_clips, sample_graph):
        """Test handling when optional columns are missing from DataFrames."""
        minimal_ideas = pd.DataFrame({
            'idea_id': ['minimal_idea'],
            'label': ['Minimal Idea'],
            'degree_centrality': [0.5]
            # Missing pmi_mean, count, rep_quote
        })
        
        with patch('src.aig.cards.select_best_quotes') as mock_quotes, \
             patch('src.aig.cards.aggregate_idea_stance') as mock_stance:
            
            mock_quotes.return_value = pd.DataFrame()
            mock_stance.return_value = {
                'polarity_mean': 0.0, 'certainty_mean': 0.0,
                'stance_category': 'neutral', 'confidence_level': 'low'
            }
            
            # Should handle missing optional columns gracefully
            card = build_concept_card('minimal_idea', minimal_ideas, sample_edges, sample_clips, sample_graph)
            
            assert 'error' not in card
            assert card['idea_id'] == 'minimal_idea'