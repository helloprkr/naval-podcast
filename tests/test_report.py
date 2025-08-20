"""
Test suite for weekly report generation functionality.

Tests the report module functions including weekly report generation,
insights generation, and markdown formatting.
"""

import pytest
import pandas as pd
import tempfile
import os
from pathlib import Path
from unittest.mock import patch, mock_open
from datetime import datetime
from src.aig.report import (
    weekly_report,
    generate_insights,
    _format_idea,
    _format_edge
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
def sample_edges_old_schema():
    """Sample edges DataFrame with old source/target schema."""
    return pd.DataFrame({
        'source': [
            'leverage', 'leverage', 'wealth', 'wealth', 
            'specific_knowledge', 'internet', 'reading'
        ],
        'target': [
            'wealth', 'internet', 'specific_knowledge', 'leverage',
            'reading', 'leverage', 'specific_knowledge'
        ],
        'pmi': [3.5, 2.8, 2.1, 3.5, 1.6, 2.8, 1.2],
        'weight': [25, 20, 15, 25, 10, 20, 8]
    })


@pytest.fixture
def previous_ideas():
    """Sample previous week's ideas for comparison."""
    return pd.DataFrame({
        'idea_id': ['leverage', 'wealth', 'specific_knowledge'],
        'label': ['Leverage', 'Wealth', 'Specific Knowledge'],
        'degree_centrality': [0.7, 0.6, 0.5],  # Lower values than current
        'pmi_mean': [2.5, 2.3, 1.8],
        'count': [40, 35, 25]
    })


@pytest.fixture
def temp_csv_files(sample_ideas, sample_edges):
    """Create temporary CSV files for testing."""
    with tempfile.TemporaryDirectory() as temp_dir:
        ideas_file = os.path.join(temp_dir, 'ideas.csv')
        edges_file = os.path.join(temp_dir, 'edges.csv')
        
        sample_ideas.to_csv(ideas_file, index=False)
        sample_edges.to_csv(edges_file, index=False)
        
        yield ideas_file, edges_file


@pytest.fixture
def temp_prev_csv_file(previous_ideas):
    """Create temporary CSV file for previous ideas."""
    with tempfile.TemporaryDirectory() as temp_dir:
        prev_file = os.path.join(temp_dir, 'prev_ideas.csv')
        previous_ideas.to_csv(prev_file, index=False)
        yield prev_file


class TestFormatIdea:
    """Test idea formatting for display."""
    
    def test_basic_idea_formatting(self):
        """Test basic idea formatting."""
        idea_row = pd.Series({
            'label': 'Leverage',
            'degree_centrality': 0.856,
            'pmi_mean': 2.34,
            'count': 45
        })
        
        formatted = _format_idea(idea_row)
        
        assert 'Leverage' in formatted
        assert '0.856' in formatted
        assert '2.34' in formatted
        assert '45' in formatted
        assert 'centrality:' in formatted
        assert 'PMI:' in formatted
        assert 'mentions:' in formatted
    
    def test_missing_fields_handling(self):
        """Test handling of missing fields."""
        incomplete_row = pd.Series({
            'label': 'Test Idea'
            # Missing other fields
        })
        
        formatted = _format_idea(incomplete_row)
        
        assert 'Test Idea' in formatted
        assert 'centrality: 0' in formatted  # Default values
        assert 'PMI: 0' in formatted
        assert 'mentions: 0' in formatted
    
    def test_formatting_precision(self):
        """Test number formatting precision."""
        idea_row = pd.Series({
            'label': 'Test',
            'degree_centrality': 0.123456789,
            'pmi_mean': 2.987654321,
            'count': 42
        })
        
        formatted = _format_idea(idea_row)
        
        # Should format to 3 decimal places for centrality
        assert '0.123' in formatted
        # Should format to 2 decimal places for PMI
        assert '2.99' in formatted


class TestFormatEdge:
    """Test edge formatting for display."""
    
    def test_basic_edge_formatting(self):
        """Test basic edge formatting."""
        edge_row = pd.Series({
            'source_id': 'idea1',
            'target_id': 'idea2',
            'pmi': 3.45,
            'weight': 28
        })
        
        ideas_map = {'idea1': 'First Idea', 'idea2': 'Second Idea'}
        formatted = _format_edge(edge_row, ideas_map)
        
        assert 'First Idea' in formatted
        assert 'Second Idea' in formatted
        assert '↔' in formatted  # Bidirectional arrow
        assert '3.45' in formatted
        assert '28' in formatted
        assert 'PMI:' in formatted
        assert 'weight:' in formatted
    
    def test_missing_idea_labels(self):
        """Test handling when idea labels are missing from map."""
        edge_row = pd.Series({
            'source_id': 'unknown_idea1',
            'target_id': 'unknown_idea2',
            'pmi': 2.1,
            'weight': 15
        })
        
        ideas_map = {}  # Empty map
        formatted = _format_edge(edge_row, ideas_map)
        
        # Should fall back to IDs
        assert 'unknown_idea1' in formatted
        assert 'unknown_idea2' in formatted
        assert '2.1' in formatted
        assert '15' in formatted
    
    def test_edge_formatting_precision(self):
        """Test number formatting precision for edges."""
        edge_row = pd.Series({
            'source_id': 'idea1',
            'target_id': 'idea2',
            'pmi': 3.456789,
            'weight': 27.89
        })
        
        ideas_map = {'idea1': 'Idea 1', 'idea2': 'Idea 2'}
        formatted = _format_edge(edge_row, ideas_map)
        
        # PMI should be 2 decimal places
        assert '3.46' in formatted
        # Weight should be rounded to integer
        assert '28' in formatted


class TestWeeklyReport:
    """Test weekly report generation."""
    
    def test_basic_report_generation(self, temp_csv_files):
        """Test basic report generation without comparison."""
        ideas_file, edges_file = temp_csv_files
        
        report = weekly_report(ideas_file, edges_file)
        
        assert isinstance(report, str)
        assert len(report) > 0
        
        # Check for expected sections
        assert '# Weekly Graph Report' in report
        assert '## Summary Statistics' in report
        assert '## Top 10 Most Central Ideas' in report
        assert '## Top 10 Strongest Connections' in report
        assert '## Thematic Clusters' in report
        assert '## Distribution Analysis' in report
        assert '## Editorial Recommendations' in report
        
        # Check for content
        assert 'Total Ideas:' in report
        assert 'Total Edges:' in report
        assert 'Leverage' in report  # Should include high-centrality idea
    
    def test_report_with_comparison(self, temp_csv_files, temp_prev_csv_file):
        """Test report generation with previous week comparison."""
        ideas_file, edges_file = temp_csv_files
        prev_file = temp_prev_csv_file
        
        report = weekly_report(ideas_file, edges_file, prev_file)
        
        assert '## Changes from Previous Week' in report
        assert '### New Ideas' in report
        assert '### Top Rising Ideas' in report
        
        # Should identify new ideas (reading, internet not in previous)
        assert 'Reading' in report or 'Internet' in report
    
    def test_report_with_old_edge_schema(self, sample_ideas, sample_edges_old_schema):
        """Test report generation with old edge schema."""
        with tempfile.TemporaryDirectory() as temp_dir:
            ideas_file = os.path.join(temp_dir, 'ideas.csv')
            edges_file = os.path.join(temp_dir, 'edges.csv')
            
            sample_ideas.to_csv(ideas_file, index=False)
            sample_edges_old_schema.to_csv(edges_file, index=False)
            
            report = weekly_report(ideas_file, edges_file)
            
            # Should work with old schema
            assert '# Weekly Graph Report' in report
            assert 'Total Edges:' in report
    
    def test_report_file_saving(self, temp_csv_files):
        """Test saving report to file."""
        ideas_file, edges_file = temp_csv_files
        
        with tempfile.TemporaryDirectory() as temp_dir:
            output_file = os.path.join(temp_dir, 'report.md')
            
            report = weekly_report(ideas_file, edges_file, output_path=output_file)
            
            # Should save file
            assert os.path.exists(output_file)
            
            # File content should match returned content
            with open(output_file, 'r', encoding='utf-8') as f:
                saved_content = f.read()
            
            assert saved_content == report
    
    def test_empty_dataframes_handling(self):
        """Test handling of empty DataFrames."""
        with tempfile.TemporaryDirectory() as temp_dir:
            # Create empty CSV files
            empty_ideas_file = os.path.join(temp_dir, 'empty_ideas.csv')
            empty_edges_file = os.path.join(temp_dir, 'empty_edges.csv')
            
            pd.DataFrame(columns=['idea_id', 'label', 'degree_centrality']).to_csv(empty_ideas_file, index=False)
            pd.DataFrame(columns=['source_id', 'target_id', 'pmi', 'weight']).to_csv(empty_edges_file, index=False)
            
            report = weekly_report(empty_ideas_file, empty_edges_file)
            
            # Should handle empty data gracefully
            assert '# Weekly Graph Report' in report
            assert 'Total Ideas: 0' in report
            assert 'Total Edges: 0' in report
    
    def test_missing_previous_file_handling(self, temp_csv_files):
        """Test handling when previous file doesn't exist."""
        ideas_file, edges_file = temp_csv_files
        nonexistent_file = '/nonexistent/path/file.csv'
        
        report = weekly_report(ideas_file, edges_file, nonexistent_file)
        
        # Should work without comparison section
        assert '# Weekly Graph Report' in report
        assert '## Changes from Previous Week' not in report
    
    @patch('src.aig.report.datetime')
    def test_timestamp_in_report(self, mock_datetime, temp_csv_files):
        """Test that report includes proper timestamp."""
        ideas_file, edges_file = temp_csv_files
        
        # Mock datetime
        mock_now = datetime(2023, 12, 25, 14, 30, 0)
        mock_datetime.now.return_value = mock_now
        
        report = weekly_report(ideas_file, edges_file)
        
        assert '2023-12-25 14:30' in report
    
    def test_quartile_calculations(self, temp_csv_files):
        """Test that quartile calculations are included."""
        ideas_file, edges_file = temp_csv_files
        
        report = weekly_report(ideas_file, edges_file)
        
        # Should include distribution analysis
        assert 'PMI Distribution' in report
        assert 'Centrality Distribution' in report
        assert 'Q1 (25%)' in report
        assert 'Median:' in report
        assert 'Q3 (75%)' in report
    
    def test_cluster_analysis(self, temp_csv_files):
        """Test that cluster analysis is included."""
        ideas_file, edges_file = temp_csv_files
        
        report = weekly_report(ideas_file, edges_file)
        
        assert '## Thematic Clusters' in report
        assert 'Cluster' in report
    
    def test_editorial_recommendations(self, temp_csv_files):
        """Test editorial recommendations section."""
        ideas_file, edges_file = temp_csv_files
        
        report = weekly_report(ideas_file, edges_file)
        
        assert '## Editorial Recommendations' in report
        assert '## New Concept Cards to Review' in report


class TestGenerateInsights:
    """Test insight generation functionality."""
    
    def test_basic_insights_generation(self, sample_ideas, sample_edges):
        """Test basic insight generation."""
        insights = generate_insights(sample_ideas, sample_edges)
        
        assert isinstance(insights, list)
        assert all(isinstance(insight, str) for insight in insights)
    
    def test_rare_connections_insight(self, sample_ideas):
        """Test detection of rare but significant connections."""
        # Create edges with high PMI but low weight
        rare_edges = pd.DataFrame({
            'source_id': ['idea1', 'idea2'],
            'target_id': ['idea2', 'idea3'],
            'pmi': [5.0, 4.8],  # High PMI
            'weight': [2, 3]    # Low weight
        })
        
        insights = generate_insights(sample_ideas, rare_edges)
        
        # Should detect rare but significant connections
        rare_insights = [i for i in insights if 'rare but significant' in i]
        assert len(rare_insights) > 0
    
    def test_hub_detection(self, sample_edges):
        """Test detection of hub concepts."""
        # Create ideas with very high centrality
        hub_ideas = pd.DataFrame({
            'idea_id': ['hub1', 'hub2', 'normal1'],
            'label': ['Major Hub', 'Another Hub', 'Normal Idea'],
            'degree_centrality': [0.95, 0.97, 0.3],  # First two are clear hubs
            'pmi_mean': [3.0, 2.8, 1.5],
            'count': [100, 90, 20]
        })
        
        insights = generate_insights(hub_ideas, sample_edges)
        
        # Should identify key hub concepts
        hub_insights = [i for i in insights if 'hub concepts' in i]
        assert len(hub_insights) > 0
        
        if hub_insights:
            assert 'Major Hub' in hub_insights[0] or 'Another Hub' in hub_insights[0]
    
    def test_density_insights(self, sample_ideas):
        """Test graph density insights."""
        # Test sparse graph
        sparse_edges = pd.DataFrame({
            'source_id': ['idea1'],
            'target_id': ['idea2'],
            'pmi': [2.0],
            'weight': [10]
        })
        
        sparse_insights = generate_insights(sample_ideas, sparse_edges)
        sparse_density_insights = [i for i in sparse_insights if 'sparse' in i]
        
        # Should suggest lowering threshold for sparse graph
        assert any('sparse' in insight for insight in sparse_insights)
        
        # Test dense graph
        n_ideas = len(sample_ideas)
        # Create many edges (approaching complete graph)
        dense_edges_data = []
        for i in range(n_ideas):
            for j in range(i+1, n_ideas):
                dense_edges_data.append({
                    'source_id': sample_ideas.iloc[i]['idea_id'],
                    'target_id': sample_ideas.iloc[j]['idea_id'],
                    'pmi': 2.0,
                    'weight': 10
                })
        
        dense_edges = pd.DataFrame(dense_edges_data)
        dense_insights = generate_insights(sample_ideas, dense_edges)
        
        # Should suggest raising threshold for dense graph
        assert any('dense' in insight for insight in dense_insights)
    
    def test_empty_dataframes_insights(self):
        """Test insights with empty DataFrames."""
        empty_ideas = pd.DataFrame()
        empty_edges = pd.DataFrame()
        
        insights = generate_insights(empty_ideas, empty_edges)
        
        # Should handle empty data gracefully
        assert isinstance(insights, list)
        # Might be empty or have basic insights about empty data
    
    def test_single_idea_insights(self, sample_edges):
        """Test insights with single idea."""
        single_idea = pd.DataFrame({
            'idea_id': ['only_idea'],
            'label': ['Only Idea'],
            'degree_centrality': [1.0],
            'pmi_mean': [0.0],
            'count': [10]
        })
        
        insights = generate_insights(single_idea, sample_edges)
        
        # Should handle single idea gracefully
        assert isinstance(insights, list)


class TestEdgeCasesAndIntegration:
    """Test edge cases and integration scenarios."""
    
    def test_malformed_csv_handling(self):
        """Test handling of malformed CSV files."""
        with tempfile.TemporaryDirectory() as temp_dir:
            bad_file = os.path.join(temp_dir, 'bad.csv')
            
            # Create malformed CSV
            with open(bad_file, 'w') as f:
                f.write('invalid,csv,content\nwith,missing,columns\n')
            
            # Should raise appropriate error when columns are missing
            with pytest.raises((KeyError, pd.errors.EmptyDataError)):
                weekly_report(bad_file, bad_file)
    
    def test_unicode_handling_in_report(self, sample_edges):
        """Test handling of Unicode characters in reports."""
        unicode_ideas = pd.DataFrame({
            'idea_id': ['unicode_idea'],
            'label': ['Leverage — Force Multiplication'],
            'degree_centrality': [0.8],
            'pmi_mean': [2.5],
            'count': [30],
            'rep_quote': ['Leverage is "force multiplication" — you want it.']
        })
        
        with tempfile.TemporaryDirectory() as temp_dir:
            ideas_file = os.path.join(temp_dir, 'unicode_ideas.csv')
            edges_file = os.path.join(temp_dir, 'edges.csv')
            
            unicode_ideas.to_csv(ideas_file, index=False, encoding='utf-8')
            sample_edges.to_csv(edges_file, index=False)
            
            report = weekly_report(ideas_file, edges_file)
            
            # Should handle Unicode without errors
            assert 'Leverage — Force Multiplication' in report
    
    def test_very_large_numbers_formatting(self, sample_edges):
        """Test formatting of very large numbers."""
        large_ideas = pd.DataFrame({
            'idea_id': ['large_idea'],
            'label': ['Large Idea'],
            'degree_centrality': [0.999999999],
            'pmi_mean': [99.999999],
            'count': [999999]
        })
        
        with tempfile.TemporaryDirectory() as temp_dir:
            ideas_file = os.path.join(temp_dir, 'large_ideas.csv')
            edges_file = os.path.join(temp_dir, 'edges.csv')
            
            large_ideas.to_csv(ideas_file, index=False)
            sample_edges.to_csv(edges_file, index=False)
            
            report = weekly_report(ideas_file, edges_file)
            
            # Should format large numbers appropriately
            assert '1.000' in report  # Centrality formatted to 3 places
            assert '100.00' in report  # PMI formatted to 2 places
            assert '999999' in report  # Count as integer
    
    def test_comparison_with_partial_overlap(self, temp_csv_files):
        """Test comparison when only some ideas overlap between weeks."""
        ideas_file, edges_file = temp_csv_files
        
        # Create previous data with partial overlap
        partial_overlap = pd.DataFrame({
            'idea_id': ['leverage', 'old_idea', 'another_old'],
            'label': ['Leverage', 'Old Idea', 'Another Old'],
            'degree_centrality': [0.5, 0.4, 0.3],
            'pmi_mean': [2.0, 1.5, 1.0],
            'count': [30, 20, 15]
        })
        
        with tempfile.TemporaryDirectory() as temp_dir:
            prev_file = os.path.join(temp_dir, 'prev.csv')
            partial_overlap.to_csv(prev_file, index=False)
            
            report = weekly_report(ideas_file, edges_file, prev_file)
            
            # Should handle partial overlap correctly
            assert '## Changes from Previous Week' in report
            assert '### New Ideas' in report
            # Should show new ideas that weren't in previous
            assert 'Wealth' in report or 'Internet' in report
    
    def test_identical_current_and_previous(self, temp_csv_files):
        """Test comparison when current and previous are identical."""
        ideas_file, edges_file = temp_csv_files
        
        report = weekly_report(ideas_file, edges_file, ideas_file)  # Use same file as previous
        
        # Should handle identical data gracefully
        assert '## Changes from Previous Week' in report
        # Might not have new ideas or rising ideas sections if data is identical
    
    def test_report_footer_and_metadata(self, temp_csv_files):
        """Test that report includes proper footer and metadata."""
        ideas_file, edges_file = temp_csv_files
        
        report = weekly_report(ideas_file, edges_file)
        
        # Should include footer
        assert 'Generated by Naval Atomic Ideas Graph' in report
        assert '---' in report  # Markdown horizontal rule
        
        # Should include generation timestamp
        assert 'Generated:' in report