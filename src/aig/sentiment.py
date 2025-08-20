"""
Sentiment and stance analysis module for atomic ideas.

Provides lightweight sentiment polarity and certainty scoring using
VADER (if available) or rule-based fallback approaches.
"""

from typing import Dict, List, Tuple, Optional
import re
import pandas as pd
import numpy as np

# Try to import VADER, fall back to rule-based if not available
try:
    from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
    VADER_AVAILABLE = True
except ImportError:
    VADER_AVAILABLE = False


# Rule-based sentiment lexicons (fallback when VADER not available)
POSITIVE_WORDS = {
    'good', 'great', 'excellent', 'amazing', 'wonderful', 'fantastic', 'love',
    'happy', 'joy', 'brilliant', 'success', 'win', 'best', 'perfect', 'beautiful',
    'positive', 'fortunate', 'lucky', 'benefit', 'advantage', 'wealth', 'rich',
    'abundance', 'prosperity', 'growth', 'gain', 'profit', 'valuable', 'useful'
}

NEGATIVE_WORDS = {
    'bad', 'terrible', 'awful', 'horrible', 'hate', 'sad', 'anger', 'fear',
    'fail', 'failure', 'worst', 'ugly', 'negative', 'unfortunate', 'unlucky',
    'disadvantage', 'poor', 'poverty', 'loss', 'debt', 'crisis', 'problem',
    'issue', 'difficult', 'hard', 'struggle', 'pain', 'suffer', 'wrong', 'mistake'
}

# Hedging and certainty markers
HEDGING_WORDS = {
    'maybe', 'perhaps', 'possibly', 'might', 'could', 'would', 'should',
    'probably', 'likely', 'unlikely', 'sometimes', 'often', 'rarely',
    'generally', 'usually', 'typically', 'tends', 'seems', 'appears'
}

CERTAINTY_WORDS = {
    'definitely', 'certainly', 'absolutely', 'always', 'never', 'must',
    'will', 'clearly', 'obviously', 'undoubtedly', 'surely', 'guarantee',
    'proven', 'fact', 'true', 'false', 'impossible', 'inevitable'
}


def sentiment_polarity(text: str) -> float:
    """
    Calculate sentiment polarity score for text.
    
    Returns a score between -1 (negative) and 1 (positive).
    Uses VADER if available, otherwise falls back to rule-based approach.
    """
    if not text:
        return 0.0
    
    if VADER_AVAILABLE:
        analyzer = SentimentIntensityAnalyzer()
        scores = analyzer.polarity_scores(text)
        return scores['compound']  # Compound score ranges from -1 to 1
    else:
        # Rule-based fallback
        words = text.lower().split()
        
        positive_count = sum(1 for word in words if word in POSITIVE_WORDS)
        negative_count = sum(1 for word in words if word in NEGATIVE_WORDS)
        
        total_sentiment_words = positive_count + negative_count
        if total_sentiment_words == 0:
            return 0.0
        
        # Calculate polarity as ratio of positive to total sentiment words
        # Scaled to -1 to 1 range
        polarity = (positive_count - negative_count) / total_sentiment_words
        return polarity


def certainty_score(text: str) -> float:
    """
    Calculate certainty/confidence score for text.
    
    Returns a score between 0 (uncertain/hedged) and 1 (certain/confident).
    Based on presence of hedging vs certainty markers.
    """
    if not text:
        return 0.5
    
    words = text.lower().split()
    
    hedging_count = sum(1 for word in words if word in HEDGING_WORDS)
    certainty_count = sum(1 for word in words if word in CERTAINTY_WORDS)
    
    total_markers = hedging_count + certainty_count
    if total_markers == 0:
        return 0.5  # Neutral certainty if no markers found
    
    # Calculate certainty as ratio of certainty markers to total markers
    cert_score = certainty_count / total_markers
    return cert_score


def analyze_stance(text: str) -> Dict[str, float]:
    """
    Analyze both sentiment and certainty for a piece of text.
    
    Returns:
        Dict with 'polarity' (-1 to 1) and 'certainty' (0 to 1) scores
    """
    return {
        'polarity': sentiment_polarity(text),
        'certainty': certainty_score(text)
    }


def aggregate_idea_stance(clips_df: pd.DataFrame, idea_id: str) -> Dict[str, any]:
    """
    Aggregate stance metrics for all clips belonging to an idea.
    
    Args:
        clips_df: DataFrame with clips including 'quote' and 'idea_id' columns
        idea_id: The idea to aggregate stance for
    
    Returns:
        Dict with aggregated stance metrics
    """
    # Filter clips for this idea
    idea_clips = clips_df[clips_df['idea_id'] == idea_id]
    
    if idea_clips.empty:
        return {
            'polarity_mean': 0.0,
            'polarity_std': 0.0,
            'certainty_mean': 0.5,
            'certainty_std': 0.0,
            'stance_category': 'neutral',
            'confidence_level': 'moderate'
        }
    
    # Analyze each clip
    polarities = []
    certainties = []
    
    for _, clip in idea_clips.iterrows():
        stance = analyze_stance(clip.get('quote', ''))
        polarities.append(stance['polarity'])
        certainties.append(stance['certainty'])
    
    # Calculate aggregates
    polarity_mean = np.mean(polarities)
    polarity_std = np.std(polarities)
    certainty_mean = np.mean(certainties)
    certainty_std = np.std(certainties)
    
    # Categorize stance
    if polarity_mean > 0.3:
        stance_category = 'positive'
    elif polarity_mean < -0.3:
        stance_category = 'negative'
    else:
        stance_category = 'neutral'
    
    # Categorize confidence
    if certainty_mean > 0.7:
        confidence_level = 'high'
    elif certainty_mean < 0.3:
        confidence_level = 'low'
    else:
        confidence_level = 'moderate'
    
    return {
        'polarity_mean': polarity_mean,
        'polarity_std': polarity_std,
        'certainty_mean': certainty_mean,
        'certainty_std': certainty_std,
        'stance_category': stance_category,
        'confidence_level': confidence_level
    }


def batch_analyze_ideas(ideas_df: pd.DataFrame, clips_df: pd.DataFrame) -> pd.DataFrame:
    """
    Analyze stance for all ideas in batch.
    
    Args:
        ideas_df: DataFrame with ideas
        clips_df: DataFrame with clips
    
    Returns:
        DataFrame with ideas and their stance metrics added
    """
    ideas_with_stance = ideas_df.copy()
    
    stance_data = []
    for idea_id in ideas_df['idea_id']:
        stance = aggregate_idea_stance(clips_df, idea_id)
        stance['idea_id'] = idea_id
        stance_data.append(stance)
    
    stance_df = pd.DataFrame(stance_data)
    
    # Merge stance data with ideas
    ideas_with_stance = ideas_with_stance.merge(
        stance_df,
        on='idea_id',
        how='left'
    )
    
    # Fill NaN values for ideas without clips
    ideas_with_stance['polarity_mean'] = ideas_with_stance['polarity_mean'].fillna(0.0)
    ideas_with_stance['certainty_mean'] = ideas_with_stance['certainty_mean'].fillna(0.5)
    ideas_with_stance['stance_category'] = ideas_with_stance['stance_category'].fillna('neutral')
    ideas_with_stance['confidence_level'] = ideas_with_stance['confidence_level'].fillna('moderate')
    
    return ideas_with_stance