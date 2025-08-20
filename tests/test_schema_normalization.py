"""
Test suite for edge schema normalization functionality.

Tests the normalize_edges function from utils.py which handles conversion
between different edge DataFrame schemas (source/target vs source_id/target_id).
"""

import pytest
import pandas as pd
from src.aig.utils import normalize_edges


@pytest.fixture
def edges_with_source_target():
    """Edge DataFrame with source/target columns."""
    return pd.DataFrame({
        'source': ['idea_1', 'idea_2', 'idea_3'],
        'target': ['idea_2', 'idea_3', 'idea_1'],
        'pmi': [2.5, 1.8, 3.2],
        'weight': [10, 15, 8]
    })


@pytest.fixture
def edges_with_source_id_target_id():
    """Edge DataFrame with source_id/target_id columns (already normalized)."""
    return pd.DataFrame({
        'source_id': ['idea_1', 'idea_2', 'idea_3'],
        'target_id': ['idea_2', 'idea_3', 'idea_1'],
        'pmi': [2.5, 1.8, 3.2],
        'weight': [10, 15, 8]
    })


@pytest.fixture
def mixed_columns_edges():
    """Edge DataFrame with mixed column naming."""
    return pd.DataFrame({
        'source': ['idea_1', 'idea_2'],
        'target_id': ['idea_2', 'idea_3'],
        'pmi': [2.5, 1.8],
        'weight': [10, 15]
    })


@pytest.fixture
def incomplete_edges():
    """Edge DataFrame missing required columns."""
    return pd.DataFrame({
        'source': ['idea_1', 'idea_2'],
        'target': ['idea_2', 'idea_3'],
        'pmi': [2.5, 1.8]
        # Missing 'weight' column
    })


@pytest.fixture
def empty_edges():
    """Empty edge DataFrame."""
    return pd.DataFrame()


class TestNormalizeEdges:
    """Test cases for the normalize_edges function."""
    
    def test_normalize_source_target_to_source_id_target_id(self, edges_with_source_target):
        """Test renaming source/target columns to source_id/target_id."""
        result = normalize_edges(edges_with_source_target)
        
        # Check column names
        expected_columns = ['source_id', 'target_id', 'pmi', 'weight']
        assert list(result.columns) == expected_columns
        
        # Check data integrity
        assert len(result) == 3
        assert result['source_id'].tolist() == ['idea_1', 'idea_2', 'idea_3']
        assert result['target_id'].tolist() == ['idea_2', 'idea_3', 'idea_1']
        assert result['pmi'].tolist() == [2.5, 1.8, 3.2]
        assert result['weight'].tolist() == [10, 15, 8]
    
    def test_already_normalized_edges_unchanged(self, edges_with_source_id_target_id):
        """Test that already normalized edges are not modified."""
        original_columns = list(edges_with_source_id_target_id.columns)
        result = normalize_edges(edges_with_source_id_target_id)
        
        # Should have same columns
        assert list(result.columns) == original_columns
        
        # Should have same data
        pd.testing.assert_frame_equal(result, edges_with_source_id_target_id)
    
    def test_mixed_column_naming(self, mixed_columns_edges):
        """Test handling of mixed column naming (some old, some new)."""
        result = normalize_edges(mixed_columns_edges)
        
        # Should have normalized columns
        expected_columns = ['source_id', 'target_id', 'pmi', 'weight']
        assert list(result.columns) == expected_columns
        
        # Check data
        assert result['source_id'].tolist() == ['idea_1', 'idea_2']
        assert result['target_id'].tolist() == ['idea_2', 'idea_3']
    
    def test_empty_dataframe_handling(self, empty_edges):
        """Test that empty DataFrames are handled gracefully."""
        result = normalize_edges(empty_edges)
        
        # Should return the same empty DataFrame
        assert result.empty
        pd.testing.assert_frame_equal(result, empty_edges)
    
    def test_none_input_handling(self):
        """Test that None input is handled gracefully."""
        result = normalize_edges(None)
        assert result is None
    
    def test_missing_required_columns_raises_error(self, incomplete_edges):
        """Test that missing required columns raise ValueError."""
        with pytest.raises(ValueError) as exc_info:
            normalize_edges(incomplete_edges)
        
        error_msg = str(exc_info.value)
        assert "Missing required edge columns" in error_msg
        assert "weight" in error_msg
        assert "Available columns" in error_msg
    
    def test_missing_pmi_column_raises_error(self):
        """Test that missing PMI column raises ValueError."""
        edges_no_pmi = pd.DataFrame({
            'source': ['idea_1', 'idea_2'],
            'target': ['idea_2', 'idea_3'],
            'weight': [10, 15]
            # Missing 'pmi' column
        })
        
        with pytest.raises(ValueError) as exc_info:
            normalize_edges(edges_no_pmi)
        
        error_msg = str(exc_info.value)
        assert "Missing required edge columns" in error_msg
        assert "pmi" in error_msg
    
    def test_missing_all_edge_id_columns_raises_error(self):
        """Test that missing both source/target columns raises ValueError."""
        edges_no_ids = pd.DataFrame({
            'pmi': [2.5, 1.8],
            'weight': [10, 15]
            # Missing source/target and source_id/target_id columns
        })
        
        with pytest.raises(ValueError) as exc_info:
            normalize_edges(edges_no_ids)
        
        error_msg = str(exc_info.value)
        assert "Missing required edge columns" in error_msg
        assert "source_id" in error_msg
        assert "target_id" in error_msg
    
    def test_dataframe_not_modified_in_place(self, edges_with_source_target):
        """Test that original DataFrame is not modified."""
        original_columns = list(edges_with_source_target.columns)
        original_data = edges_with_source_target.copy()
        
        result = normalize_edges(edges_with_source_target)
        
        # Original should be unchanged
        assert list(edges_with_source_target.columns) == original_columns
        pd.testing.assert_frame_equal(edges_with_source_target, original_data)
        
        # Result should have new columns
        assert 'source_id' in result.columns
        assert 'target_id' in result.columns
    
    def test_additional_columns_preserved(self):
        """Test that additional columns beyond required ones are preserved."""
        edges_with_extra = pd.DataFrame({
            'source': ['idea_1', 'idea_2'],
            'target': ['idea_2', 'idea_3'],
            'pmi': [2.5, 1.8],
            'weight': [10, 15],
            'extra_column': ['a', 'b'],
            'another_extra': [100, 200]
        })
        
        result = normalize_edges(edges_with_extra)
        
        # Should have normalized required columns plus extras
        expected_columns = ['source_id', 'target_id', 'pmi', 'weight', 'extra_column', 'another_extra']
        assert list(result.columns) == expected_columns
        
        # Extra columns should be preserved
        assert result['extra_column'].tolist() == ['a', 'b']
        assert result['another_extra'].tolist() == [100, 200]
    
    def test_data_types_preserved(self):
        """Test that data types are preserved during normalization."""
        edges_typed = pd.DataFrame({
            'source': ['idea_1', 'idea_2'],
            'target': ['idea_2', 'idea_3'],
            'pmi': [2.5, 1.8],
            'weight': [10, 15]
        })
        
        # Set specific dtypes
        edges_typed['pmi'] = edges_typed['pmi'].astype('float32')
        edges_typed['weight'] = edges_typed['weight'].astype('int32')
        
        result = normalize_edges(edges_typed)
        
        # Data types should be preserved
        assert result['pmi'].dtype == 'float32'
        assert result['weight'].dtype == 'int32'
        assert result['source_id'].dtype == 'object'  # string type
        assert result['target_id'].dtype == 'object'  # string type


class TestEdgeCasesAndValidation:
    """Test edge cases and validation logic."""
    
    def test_duplicate_column_handling(self):
        """Test behavior when both old and new column names exist."""
        edges_duplicate = pd.DataFrame({
            'source': ['idea_1', 'idea_2'],
            'source_id': ['idea_3', 'idea_4'],  # Conflict with source
            'target': ['idea_2', 'idea_3'],
            'target_id': ['idea_4', 'idea_5'],  # Conflict with target
            'pmi': [2.5, 1.8],
            'weight': [10, 15]
        })
        
        result = normalize_edges(edges_duplicate)
        
        # When both exist, should prefer the _id versions
        assert result['source_id'].tolist() == ['idea_3', 'idea_4']
        assert result['target_id'].tolist() == ['idea_4', 'idea_5']
        
        # Should not have the old column names
        assert 'source' not in result.columns
        assert 'target' not in result.columns
    
    def test_case_sensitivity_of_column_names(self):
        """Test that column name matching is case sensitive."""
        edges_case = pd.DataFrame({
            'Source': ['idea_1', 'idea_2'],  # Capital S
            'TARGET': ['idea_2', 'idea_3'],  # All caps
            'pmi': [2.5, 1.8],
            'weight': [10, 15]
        })
        
        # Should not match case-different column names
        with pytest.raises(ValueError) as exc_info:
            normalize_edges(edges_case)
        
        error_msg = str(exc_info.value)
        assert "Missing required edge columns" in error_msg
        assert "source_id" in error_msg
        assert "target_id" in error_msg
    
    def test_very_large_dataframe_performance(self):
        """Test performance with a larger DataFrame."""
        # Create a larger test dataset
        n_edges = 1000
        sources = [f'idea_{i}' for i in range(n_edges)]
        targets = [f'idea_{(i+1) % n_edges}' for i in range(n_edges)]
        
        large_edges = pd.DataFrame({
            'source': sources,
            'target': targets,
            'pmi': [1.0] * n_edges,
            'weight': [1] * n_edges
        })
        
        result = normalize_edges(large_edges)
        
        # Should handle large DataFrames efficiently
        assert len(result) == n_edges
        assert list(result.columns) == ['source_id', 'target_id', 'pmi', 'weight']
        assert result['source_id'].tolist() == sources
        assert result['target_id'].tolist() == targets