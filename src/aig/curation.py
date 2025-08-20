"""
Curation module for scoring and selecting diverse, high-quality clips.

This module implements a multi-factor scoring system that evaluates clips based on:
- Readability (Flesch score)
- Specificity (inverse document frequency)
- Graph proximity (PMI to seed ideas)
- Centrality (importance in the graph)
- Length suitability
"""

from typing import List, Dict, Any, Optional, Set
import pandas as pd
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
import re
from .utils import normalize_edges


def _flesch_reading_ease(text: str) -> float:
    """Calculate Flesch Reading Ease score (higher = easier to read)."""
    # Count sentences
    sentences = len(re.split(r'[.!?]+', text.strip()))
    if sentences == 0:
        sentences = 1
    
    # Count words
    words = text.split()
    word_count = len(words)
    if word_count == 0:
        return 0.0
    
    # Count syllables (approximation)
    syllables = 0
    for word in words:
        word = word.lower().strip('.,!?;:"')
        # Simple syllable counting: count vowel groups
        syllables += max(1, len(re.findall(r'[aeiouAEIOU]+', word)))
    
    # Flesch formula
    if word_count > 0 and sentences > 0:
        avg_sentence_length = word_count / sentences
        avg_syllables_per_word = syllables / word_count
        score = 206.835 - 1.015 * avg_sentence_length - 84.6 * avg_syllables_per_word
        # Normalize to 0-100 range
        return max(0, min(100, score))
    return 50.0


def _calculate_specificity(clips_df: pd.DataFrame) -> pd.Series:
    """Calculate TF-IDF based specificity scores."""
    if clips_df.empty:
        return pd.Series(index=clips_df.index, dtype=float)
    
    # Use TF-IDF to measure specificity
    vectorizer = TfidfVectorizer(
        max_features=100,
        stop_words='english',
        ngram_range=(1, 2)
    )
    
    try:
        tfidf_matrix = vectorizer.fit_transform(clips_df['quote'].fillna(''))
        # Average TF-IDF score per document
        specificity = np.array(tfidf_matrix.mean(axis=1)).flatten()
    except:
        # Fallback if TF-IDF fails
        specificity = np.ones(len(clips_df)) * 0.5
    
    return pd.Series(specificity, index=clips_df.index)


def score_clips(
    clips_df: pd.DataFrame,
    ideas_df: pd.DataFrame,
    edges_df: pd.DataFrame,
    seed_idea_ids: List[str],
    weights: Optional[Dict[str, float]] = None
) -> pd.DataFrame:
    """
    Score clips based on multiple quality factors.
    
    Args:
        clips_df: DataFrame with clips (quote, idea_id, start_s, end_s, episode_id)
        ideas_df: DataFrame with ideas (idea_id, label, degree_centrality, pmi_mean)
        edges_df: DataFrame with edges (source_id, target_id, pmi, weight)
        seed_idea_ids: List of seed idea IDs to score proximity against
        weights: Optional weight dictionary for scoring factors
    
    Returns:
        DataFrame with clips and their scores
    """
    if clips_df.empty:
        return clips_df.copy()
    
    # Normalize edge schema
    edges_df = normalize_edges(edges_df)
    
    # Default weights
    if weights is None:
        weights = {
            'readability': 0.25,
            'specificity': 0.20,
            'proximity': 0.25,
            'centrality': 0.15,
            'length': 0.15
        }
    
    scored = clips_df.copy()
    
    # 1. Readability scores
    scored['readability'] = scored['quote'].apply(_flesch_reading_ease) / 100.0
    
    # 2. Specificity scores
    scored['specificity'] = _calculate_specificity(scored)
    
    # 3. Proximity to seed ideas (via PMI)
    proximity_scores = []
    seed_set = set(seed_idea_ids)
    
    for _, clip in scored.iterrows():
        clip_idea = clip.get('idea_id', '')
        
        if clip_idea in seed_set:
            # Direct match with seed
            proximity = 1.0
        else:
            # Check PMI with seed ideas
            pmis = []
            for seed_id in seed_idea_ids:
                # Check both directions in edges
                edge1 = edges_df[(edges_df['source_id'] == seed_id) & (edges_df['target_id'] == clip_idea)]
                edge2 = edges_df[(edges_df['source_id'] == clip_idea) & (edges_df['target_id'] == seed_id)]
                
                if not edge1.empty:
                    pmis.append(edge1.iloc[0]['pmi'])
                if not edge2.empty:
                    pmis.append(edge2.iloc[0]['pmi'])
            
            if pmis:
                # Normalize PMI (typically ranges -5 to +5)
                proximity = (max(pmis) + 5) / 10.0
            else:
                proximity = 0.0
        
        proximity_scores.append(min(1.0, proximity))
    
    scored['proximity'] = proximity_scores
    
    # 4. Centrality scores (from idea centrality)
    idea_centrality = ideas_df.set_index('idea_id')['degree_centrality'].to_dict()
    scored['centrality'] = scored['idea_id'].map(idea_centrality).fillna(0)
    
    # 5. Length suitability (prefer 10-30 seconds)
    clip_lengths = scored['end_s'] - scored['start_s']
    scored['length_score'] = clip_lengths.apply(
        lambda x: 1.0 if 10 <= x <= 30 else 0.7 if 5 <= x <= 60 else 0.3
    )
    
    # Calculate composite score
    scored['score'] = (
        weights['readability'] * scored['readability'] +
        weights['specificity'] * scored['specificity'] +
        weights['proximity'] * scored['proximity'] +
        weights['centrality'] * scored['centrality'] +
        weights['length'] * scored['length_score']
    )
    
    # Sort by score
    scored = scored.sort_values('score', ascending=False)
    
    return scored


def greedy_diverse_pick(
    scored_clips: pd.DataFrame,
    k: int = 5,
    min_time_gap: float = 30.0,
    episode_diversity: bool = True
) -> pd.DataFrame:
    """
    Select k diverse clips using greedy selection.
    
    Args:
        scored_clips: DataFrame with clips and scores (sorted by score)
        k: Number of clips to select
        min_time_gap: Minimum time gap between clips from same episode (seconds)
        episode_diversity: Whether to enforce episode diversity
    
    Returns:
        DataFrame with selected clips
    """
    if scored_clips.empty or k <= 0:
        return pd.DataFrame()
    
    picks = []
    used_times: Dict[str, List[tuple]] = {}  # episode_id -> [(start, end), ...]
    used_episodes: Set[str] = set()
    
    for _, clip in scored_clips.iterrows():
        if len(picks) >= k:
            break
        
        episode_id = clip['episode_id']
        start_s = clip['start_s']
        end_s = clip['end_s']
        
        # Check episode diversity
        if episode_diversity and len(picks) < k // 2:
            # For first half of picks, prefer different episodes
            if episode_id in used_episodes and len(used_episodes) < len(scored_clips['episode_id'].unique()):
                continue
        
        # Check time collision
        if episode_id in used_times:
            collision = False
            for used_start, used_end in used_times[episode_id]:
                # Check if clips are too close
                gap = min(abs(start_s - used_end), abs(used_start - end_s))
                if gap < min_time_gap:
                    collision = True
                    break
            
            if collision:
                continue
        
        # Add to picks
        picks.append(clip)
        
        # Update used times and episodes
        if episode_id not in used_times:
            used_times[episode_id] = []
        used_times[episode_id].append((start_s, end_s))
        used_episodes.add(episode_id)
    
    if not picks:
        # If no picks due to constraints, just take top k
        return scored_clips.head(k)
    
    return pd.DataFrame(picks)


def curate_clips(
    clips_df: pd.DataFrame,
    ideas_df: pd.DataFrame,
    edges_df: pd.DataFrame,
    seed: str = "leverage",
    k: int = 5,
    weights: Optional[Dict[str, float]] = None
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Main curation function that scores and selects clips.
    
    Args:
        clips_df: Clips DataFrame
        ideas_df: Ideas DataFrame
        edges_df: Edges DataFrame
        seed: Seed concept to curate around
        k: Number of clips to select
        weights: Optional scoring weights
    
    Returns:
        Tuple of (scored_clips, selected_picks)
    """
    # Normalize edge schema
    edges_df = normalize_edges(edges_df)
    
    # Find seed idea IDs
    seed_ideas = ideas_df[
        ideas_df['label'].str.lower().str.contains(seed.lower(), na=False)
    ]['idea_id'].tolist()
    
    if not seed_ideas:
        # Fallback: use most central ideas
        seed_ideas = ideas_df.nlargest(3, 'degree_centrality')['idea_id'].tolist()
    
    # Score all clips
    scored = score_clips(clips_df, ideas_df, edges_df, seed_ideas, weights)
    
    # Select diverse picks
    picks = greedy_diverse_pick(scored, k=k)
    
    return scored, picks