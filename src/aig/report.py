"""
Report module for generating weekly editorial reports.

Creates markdown reports showing graph changes, top ideas, and emerging themes.
"""

from pathlib import Path
from typing import Optional, List, Dict, Any
import pandas as pd
import numpy as np
from datetime import datetime
from .utils import normalize_edges


def _format_idea(idea_row: pd.Series) -> str:
    """Format an idea row for display."""
    label = idea_row.get('label', 'Unknown')
    centrality = idea_row.get('degree_centrality', 0)
    pmi = idea_row.get('pmi_mean', 0)
    count = idea_row.get('count', 0)
    
    return f"**{label}** (centrality: {centrality:.3f}, PMI: {pmi:.2f}, mentions: {count})"


def _format_edge(edge_row: pd.Series, ideas_map: Dict[str, str]) -> str:
    """Format an edge for display."""
    source = ideas_map.get(edge_row['source_id'], edge_row['source_id'])
    target = ideas_map.get(edge_row['target_id'], edge_row['target_id'])
    pmi = edge_row.get('pmi', 0)
    weight = edge_row.get('weight', 0)
    
    return f"**{source}** ↔ **{target}** (PMI: {pmi:.2f}, weight: {weight:.0f})"


def weekly_report(
    current_ideas_csv: str,
    current_edges_csv: str,
    prev_ideas_csv: Optional[str] = None,
    output_path: Optional[str] = None
) -> str:
    """
    Generate weekly editorial report comparing current to previous graph state.
    
    Args:
        current_ideas_csv: Path to current ideas.csv
        current_edges_csv: Path to current edges.csv
        prev_ideas_csv: Optional path to previous week's ideas.csv
        output_path: Optional path to save report
    
    Returns:
        Markdown report as string
    """
    # Load current data
    ideas_df = pd.read_csv(current_ideas_csv)
    edges_df = pd.read_csv(current_edges_csv)
    
    # Normalize edge schema
    edges_df = normalize_edges(edges_df)
    
    # Create ideas map for labels
    ideas_map = ideas_df.set_index('idea_id')['label'].to_dict()
    
    # Load previous data if available
    prev_ideas_df = None
    if prev_ideas_csv and Path(prev_ideas_csv).exists():
        prev_ideas_df = pd.read_csv(prev_ideas_csv)
    
    # Start building report
    report_lines = []
    report_lines.append(f"# Weekly Graph Report")
    report_lines.append(f"*Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}*")
    report_lines.append("")
    
    # Summary statistics
    report_lines.append("## Summary Statistics")
    report_lines.append(f"- **Total Ideas**: {len(ideas_df)}")
    report_lines.append(f"- **Total Edges**: {len(edges_df)}")
    report_lines.append(f"- **Average PMI**: {edges_df['pmi'].mean():.2f}")
    report_lines.append(f"- **Max PMI**: {edges_df['pmi'].max():.2f}")
    report_lines.append(f"- **Average Centrality**: {ideas_df['degree_centrality'].mean():.3f}")
    report_lines.append("")
    
    # Top central ideas
    report_lines.append("## Top 10 Most Central Ideas")
    top_central = ideas_df.nlargest(10, 'degree_centrality')
    for i, (_, idea) in enumerate(top_central.iterrows(), 1):
        report_lines.append(f"{i}. {_format_idea(idea)}")
    report_lines.append("")
    
    # Strongest connections
    report_lines.append("## Top 10 Strongest Connections (PMI)")
    top_edges = edges_df.nlargest(10, 'pmi')
    for i, (_, edge) in enumerate(top_edges.iterrows(), 1):
        report_lines.append(f"{i}. {_format_edge(edge, ideas_map)}")
    report_lines.append("")
    
    # New and rising ideas (if previous data available)
    if prev_ideas_df is not None:
        report_lines.append("## Changes from Previous Week")
        
        # New ideas
        prev_ids = set(prev_ideas_df['idea_id'])
        curr_ids = set(ideas_df['idea_id'])
        new_ids = curr_ids - prev_ids
        
        if new_ids:
            report_lines.append("### New Ideas")
            new_ideas = ideas_df[ideas_df['idea_id'].isin(new_ids)]
            for _, idea in new_ideas.head(10).iterrows():
                report_lines.append(f"- {_format_idea(idea)}")
            report_lines.append("")
        
        # Rising ideas (increased centrality)
        common_ids = curr_ids & prev_ids
        if common_ids:
            prev_centrality = prev_ideas_df.set_index('idea_id')['degree_centrality'].to_dict()
            curr_centrality = ideas_df.set_index('idea_id')['degree_centrality'].to_dict()
            
            changes = []
            for idea_id in common_ids:
                prev_c = prev_centrality.get(idea_id, 0)
                curr_c = curr_centrality.get(idea_id, 0)
                change = curr_c - prev_c
                if change > 0:
                    changes.append((idea_id, change, curr_c))
            
            if changes:
                changes.sort(key=lambda x: x[1], reverse=True)
                report_lines.append("### Top Rising Ideas (by centrality increase)")
                
                for idea_id, change, curr_c in changes[:10]:
                    label = ideas_map.get(idea_id, idea_id)
                    report_lines.append(f"- **{label}** (+{change:.3f} → {curr_c:.3f})")
                report_lines.append("")
    
    # Cluster analysis
    report_lines.append("## Thematic Clusters")
    
    # Group ideas by PMI strength
    high_pmi_edges = edges_df[edges_df['pmi'] > edges_df['pmi'].quantile(0.8)]
    
    # Find connected components (simplified clustering)
    from collections import defaultdict
    clusters = defaultdict(set)
    
    for _, edge in high_pmi_edges.iterrows():
        source = edge['source_id']
        target = edge['target_id']
        
        # Find or create cluster
        found_cluster = None
        for cluster_id, members in clusters.items():
            if source in members or target in members:
                found_cluster = cluster_id
                break
        
        if found_cluster is None:
            found_cluster = len(clusters)
        
        clusters[found_cluster].add(source)
        clusters[found_cluster].add(target)
    
    # Report top clusters
    cluster_sizes = [(len(members), list(members)) for members in clusters.values()]
    cluster_sizes.sort(reverse=True)
    
    for i, (size, members) in enumerate(cluster_sizes[:5], 1):
        report_lines.append(f"### Cluster {i} ({size} ideas)")
        
        # Get labels and sort by centrality
        cluster_ideas = ideas_df[ideas_df['idea_id'].isin(members)]
        cluster_ideas = cluster_ideas.nlargest(5, 'degree_centrality')
        
        for _, idea in cluster_ideas.iterrows():
            report_lines.append(f"- {idea['label']}")
        report_lines.append("")
    
    # Distribution analysis
    report_lines.append("## Distribution Analysis")
    
    # PMI distribution
    pmi_quartiles = edges_df['pmi'].quantile([0.25, 0.5, 0.75])
    report_lines.append("### PMI Distribution")
    report_lines.append(f"- Q1 (25%): {pmi_quartiles[0.25]:.2f}")
    report_lines.append(f"- Median: {pmi_quartiles[0.5]:.2f}")
    report_lines.append(f"- Q3 (75%): {pmi_quartiles[0.75]:.2f}")
    report_lines.append("")
    
    # Centrality distribution
    cent_quartiles = ideas_df['degree_centrality'].quantile([0.25, 0.5, 0.75])
    report_lines.append("### Centrality Distribution")
    report_lines.append(f"- Q1 (25%): {cent_quartiles[0.25]:.3f}")
    report_lines.append(f"- Median: {cent_quartiles[0.5]:.3f}")
    report_lines.append(f"- Q3 (75%): {cent_quartiles[0.75]:.3f}")
    report_lines.append("")
    
    # Editorial recommendations
    report_lines.append("## Editorial Recommendations")
    report_lines.append("")
    report_lines.append("Based on the current graph structure:")
    report_lines.append("")
    
    # Find underexplored high-centrality ideas
    high_central = ideas_df[ideas_df['degree_centrality'] > ideas_df['degree_centrality'].quantile(0.8)]
    low_count = high_central[high_central['count'] < high_central['count'].median()]
    
    if not low_count.empty:
        report_lines.append("### Underexplored Central Ideas")
        report_lines.append("*High centrality but low mention count - good for deep dives:*")
        for _, idea in low_count.head(5).iterrows():
            report_lines.append(f"- {idea['label']} (centrality: {idea['degree_centrality']:.3f}, mentions: {idea['count']})")
        report_lines.append("")
    
    # Find strong but isolated connections
    isolated_edges = edges_df[edges_df['pmi'] > edges_df['pmi'].quantile(0.9)]
    isolated_edges = isolated_edges.head(5)
    
    if not isolated_edges.empty:
        report_lines.append("### Strong Conceptual Bridges")
        report_lines.append("*High PMI connections worth exploring:*")
        for _, edge in isolated_edges.iterrows():
            source = ideas_map.get(edge['source_id'], edge['source_id'])
            target = ideas_map.get(edge['target_id'], edge['target_id'])
            report_lines.append(f"- {source} ↔ {target} (PMI: {edge['pmi']:.2f})")
        report_lines.append("")
    
    # New Concept Cards to Review
    report_lines.append("## New Concept Cards to Review")
    report_lines.append("")
    report_lines.append("Top 5 rising ideas that merit deeper exploration:")
    report_lines.append("")
    
    # Get top 5 ideas by a combination of centrality and recent growth
    rising_ideas = ideas_df.nlargest(5, 'degree_centrality')
    for i, (_, idea) in enumerate(rising_ideas.iterrows(), 1):
        label = idea['label']
        # Create a simple summary (first 160 chars of rep_quote)
        summary = idea.get('rep_quote', '')[:160]
        if len(summary) == 160:
            summary += "..."
        report_lines.append(f"{i}. **{label}**")
        report_lines.append(f"   - {summary}")
    report_lines.append("")
    
    # Footer
    report_lines.append("---")
    report_lines.append("*Generated by Naval Atomic Ideas Graph*")
    
    # Join report
    report = '\n'.join(report_lines)
    
    # Save if path provided
    if output_path:
        Path(output_path).write_text(report, encoding='utf-8')
    
    return report


def generate_insights(ideas_df: pd.DataFrame, edges_df: pd.DataFrame) -> List[str]:
    """
    Generate editorial insights from the graph.
    
    Args:
        ideas_df: Ideas DataFrame
        edges_df: Edges DataFrame
    
    Returns:
        List of insight strings
    """
    insights = []
    
    # Find outliers
    high_pmi_low_weight = edges_df[
        (edges_df['pmi'] > edges_df['pmi'].quantile(0.9)) &
        (edges_df['weight'] < edges_df['weight'].quantile(0.3))
    ]
    
    if not high_pmi_low_weight.empty:
        insights.append(f"Found {len(high_pmi_low_weight)} rare but significant connections (high PMI, low frequency)")
    
    # Find hub ideas
    hub_threshold = ideas_df['degree_centrality'].quantile(0.95)
    hubs = ideas_df[ideas_df['degree_centrality'] > hub_threshold]
    
    if not hubs.empty:
        hub_labels = hubs['label'].head(3).tolist()
        insights.append(f"Key hub concepts: {', '.join(hub_labels)}")
    
    # Check graph density
    possible_edges = len(ideas_df) * (len(ideas_df) - 1) / 2
    actual_edges = len(edges_df)
    density = actual_edges / possible_edges if possible_edges > 0 else 0
    
    if density < 0.05:
        insights.append("Graph is sparse - consider lowering threshold for more connections")
    elif density > 0.3:
        insights.append("Graph is dense - consider raising threshold for clearer structure")
    
    return insights