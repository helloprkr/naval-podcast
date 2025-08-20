"""
Concept Cards module for generating rich, contextual idea summaries.

Creates deterministic concept cards with summaries, quotes, neighbors,
aliases, timelines, and stance metrics without requiring LLMs.
"""

from typing import Dict, List, Any, Optional, Tuple
import pandas as pd
import numpy as np
import networkx as nx
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import re
from collections import Counter

from .editorial import _closest_label, select_best_quotes
from .sentiment import aggregate_idea_stance
from .utils import normalize_edges


def _extract_summary_sentences(clips_df: pd.DataFrame, idea_id: str, n: int = 5) -> str:
    """
    Extract top TF-IDF sentences from an idea's clips to form a summary.
    
    Args:
        clips_df: DataFrame with clips
        idea_id: The idea to summarize
        n: Number of sentences to select
    
    Returns:
        Summary string (max 400 chars)
    """
    # Get clips for this idea
    idea_clips = clips_df[clips_df['idea_id'] == idea_id]
    
    if idea_clips.empty:
        return "No clips available for this concept."
    
    quotes = idea_clips['quote'].tolist()
    
    if len(quotes) <= n:
        # If we have few quotes, just concatenate them
        summary = ' '.join(quotes)
    else:
        # Use TF-IDF to find most representative sentences
        try:
            vectorizer = TfidfVectorizer(
                max_features=50,
                stop_words='english',
                ngram_range=(1, 2)
            )
            tfidf_matrix = vectorizer.fit_transform(quotes)
            
            # Calculate importance scores (sum of TF-IDF values)
            importance_scores = np.array(tfidf_matrix.sum(axis=1)).flatten()
            
            # Get top sentences by importance
            top_indices = importance_scores.argsort()[-n:][::-1]
            top_sentences = [quotes[i] for i in top_indices]
            
            summary = ' '.join(top_sentences)
        except:
            # Fallback: just take first n quotes
            summary = ' '.join(quotes[:n])
    
    # Truncate to 400 chars
    if len(summary) > 400:
        summary = summary[:397] + "..."
    
    return summary


def _find_neighbor_relationships(
    seed_id: str,
    neighbor_id: str,
    ideas_df: pd.DataFrame,
    clips_df: pd.DataFrame
) -> str:
    """
    Describe how two ideas relate based on shared n-grams.
    
    Returns:
        One-line description of relationship
    """
    # Get representative texts for both ideas
    seed_clips = clips_df[clips_df['idea_id'] == seed_id]['quote'].tolist()
    neighbor_clips = clips_df[clips_df['idea_id'] == neighbor_id]['quote'].tolist()
    
    if not seed_clips or not neighbor_clips:
        return "Related concept"
    
    # Extract bigrams/trigrams from both
    def extract_ngrams(texts, n=2):
        ngrams = []
        for text in texts:
            words = text.lower().split()
            for i in range(len(words) - n + 1):
                ngrams.append(' '.join(words[i:i+n]))
        return ngrams
    
    seed_bigrams = set(extract_ngrams(seed_clips[:5], 2))
    neighbor_bigrams = set(extract_ngrams(neighbor_clips[:5], 2))
    
    # Find common bigrams
    common = seed_bigrams & neighbor_bigrams
    
    if common:
        # Use most common shared bigram in description
        common_phrase = list(common)[0]
        return f"Both discuss {common_phrase}"
    else:
        # Fallback to label comparison
        seed_label = ideas_df[ideas_df['idea_id'] == seed_id]['label'].iloc[0]
        neighbor_label = ideas_df[ideas_df['idea_id'] == neighbor_id]['label'].iloc[0]
        return f"{seed_label} relates to {neighbor_label}"


def _find_aliases(
    seed_id: str,
    ideas_df: pd.DataFrame,
    clips_df: pd.DataFrame,
    threshold: float = 0.7
) -> List[str]:
    """
    Find similar/alias ideas based on label similarity and TF-IDF.
    
    Returns:
        List of similar idea labels
    """
    seed_row = ideas_df[ideas_df['idea_id'] == seed_id]
    if seed_row.empty:
        return []
    
    seed_label = seed_row['label'].iloc[0]
    seed_rep = seed_row.get('rep_quote', '').iloc[0]
    
    # Find ideas with similar labels
    aliases = []
    
    for _, idea in ideas_df.iterrows():
        if idea['idea_id'] == seed_id:
            continue
        
        # Check label similarity
        label = idea['label']
        
        # Simple token overlap
        seed_tokens = set(seed_label.lower().split())
        idea_tokens = set(label.lower().split())
        
        if seed_tokens and idea_tokens:
            overlap = len(seed_tokens & idea_tokens) / len(seed_tokens | idea_tokens)
            
            if overlap >= threshold:
                aliases.append(label)
    
    # Limit to top 5
    return aliases[:5]


def _generate_timeline(
    idea_id: str,
    clips_df: pd.DataFrame
) -> Dict[str, Any]:
    """
    Generate timeline statistics for an idea.
    
    Returns:
        Dict with first_seen, last_seen, and count
    """
    idea_clips = clips_df[clips_df['idea_id'] == idea_id]
    
    if idea_clips.empty:
        return {
            'first_seen': 'N/A',
            'last_seen': 'N/A',
            'count': 0
        }
    
    # Get episode timestamps
    episodes = idea_clips['episode_id'].tolist()
    
    # For now, just use episode IDs as proxy for timeline
    # In production, you'd parse actual dates from episode metadata
    return {
        'first_seen': episodes[0] if episodes else 'N/A',
        'last_seen': episodes[-1] if episodes else 'N/A',
        'count': len(idea_clips)
    }


def build_concept_card(
    seed_label_or_id: str,
    ideas_df: pd.DataFrame,
    edges_df: pd.DataFrame,
    clips_df: pd.DataFrame,
    G: nx.Graph
) -> Dict[str, Any]:
    """
    Build a comprehensive concept card for an idea.
    
    Args:
        seed_label_or_id: Seed idea label or ID
        ideas_df: DataFrame with ideas
        edges_df: DataFrame with edges
        clips_df: DataFrame with clips
        G: NetworkX graph
    
    Returns:
        Dict with concept card data
    """
    # Normalize edges
    edges_df = normalize_edges(edges_df)
    
    # Resolve seed to idea_id
    if seed_label_or_id in ideas_df['idea_id'].values:
        seed_id = seed_label_or_id
    else:
        seed_id = _closest_label(ideas_df, seed_label_or_id)
    
    # Get seed idea details
    seed_row = ideas_df[ideas_df['idea_id'] == seed_id]
    if seed_row.empty:
        return {
            'error': f'Idea not found: {seed_label_or_id}'
        }
    
    seed_label = seed_row['label'].iloc[0]
    
    # 1. Generate summary
    summary = _extract_summary_sentences(clips_df, seed_id)
    
    # 2. Get canonical quotes
    quotes_df = select_best_quotes(clips_df, [seed_id], n=5)
    quotes = []
    for _, quote in quotes_df.iterrows():
        quotes.append({
            'text': quote['quote'],
            'episode_id': quote.get('episode_id', 'unknown'),
            'start_s': quote.get('start_s', 0),
            'end_s': quote.get('end_s', 0)
        })
    
    # 3. Find neighbors and relationships
    neighbors = []
    if seed_id in G:
        # Get edges with PMI weights
        edges = []
        for neighbor in G.neighbors(seed_id):
            edge_data = G.get_edge_data(seed_id, neighbor)
            pmi = edge_data.get('pmi', 0)
            edges.append((neighbor, pmi))
        
        # Sort by PMI and take top 5
        edges.sort(key=lambda x: x[1], reverse=True)
        
        for neighbor_id, pmi in edges[:5]:
            neighbor_row = ideas_df[ideas_df['idea_id'] == neighbor_id]
            if not neighbor_row.empty:
                neighbor_label = neighbor_row['label'].iloc[0]
                relationship = _find_neighbor_relationships(
                    seed_id, neighbor_id, ideas_df, clips_df
                )
                neighbors.append({
                    'label': neighbor_label,
                    'pmi': round(pmi, 2),
                    'relationship': relationship
                })
    
    # 4. Find aliases
    aliases = _find_aliases(seed_id, ideas_df, clips_df)
    
    # 5. Generate timeline
    timeline = _generate_timeline(seed_id, clips_df)
    
    # 6. Calculate stance
    stance = aggregate_idea_stance(clips_df, seed_id)
    
    # Build final card
    return {
        'idea_id': seed_id,
        'label': seed_label,
        'summary': summary,
        'quotes': quotes,
        'neighbors': neighbors,
        'aliases': aliases,
        'timeline': timeline,
        'stance': {
            'polarity': round(stance['polarity_mean'], 2),
            'certainty': round(stance['certainty_mean'], 2),
            'category': stance['stance_category'],
            'confidence': stance['confidence_level']
        }
    }


def batch_build_cards(
    ideas_df: pd.DataFrame,
    edges_df: pd.DataFrame,
    clips_df: pd.DataFrame,
    G: nx.Graph,
    top_n: int = 10
) -> List[Dict[str, Any]]:
    """
    Build concept cards for top N ideas by centrality.
    
    Args:
        ideas_df: DataFrame with ideas
        edges_df: DataFrame with edges  
        clips_df: DataFrame with clips
        G: NetworkX graph
        top_n: Number of cards to build
    
    Returns:
        List of concept card dicts
    """
    # Get top ideas by centrality
    top_ideas = ideas_df.nlargest(top_n, 'degree_centrality')
    
    cards = []
    for _, idea in top_ideas.iterrows():
        card = build_concept_card(
            idea['idea_id'],
            ideas_df,
            edges_df,
            clips_df,
            G
        )
        cards.append(card)
    
    return cards