"""
Copy Kit generation module for creating social media content.

Generates titles, hooks, descriptions, threads, and captions optimized for different platforms.
"""

from typing import List, Dict, Any
import random
import re


def make_titles(seed_label: str, neighbor_labels: List[str], rep_quote: str) -> List[str]:
    """
    Generate 3 video title options.
    
    Args:
        seed_label: Main concept label
        neighbor_labels: Related concept labels
        rep_quote: Representative quote
    
    Returns:
        List of 3 title options
    """
    # Clean and format labels
    seed = seed_label.title()
    neighbors = [n.title() for n in neighbor_labels[:2]]
    
    # Extract key phrase from quote
    quote_words = rep_quote.split()[:8]
    quote_snippet = ' '.join(quote_words)
    
    titles = []
    
    # Pattern 1: Direct concept focus
    titles.append(f"Naval on {seed}: The Hidden Framework")
    
    # Pattern 2: Relationship between concepts
    if neighbors:
        titles.append(f"How {seed} Creates {neighbors[0]}")
    else:
        titles.append(f"The {seed} Principle: Naval's Framework")
    
    # Pattern 3: Quote-inspired
    if len(quote_words) > 4:
        titles.append(f'"{quote_snippet}..." - Naval Ravikant')
    else:
        titles.append(f"Naval: Why {seed} Matters Most")
    
    return titles[:3]


def make_hooks(seed_label: str, rep_quote: str) -> List[str]:
    """
    Generate 5 video hooks (opening lines).
    
    Args:
        seed_label: Main concept label
        rep_quote: Representative quote
    
    Returns:
        List of 5 hook options
    """
    seed = seed_label.lower()
    
    hooks = [
        f"Most people completely misunderstand {seed}.",
        f"Naval's take on {seed} changed how I think about success.",
        f"There's a counterintuitive truth about {seed} that Naval explains perfectly.",
        f"What if everything you believed about {seed} was backwards?",
        f"Naval dropped this gem about {seed}, and it's pure gold."
    ]
    
    # Add quote-based hook if quote is short enough
    if len(rep_quote) < 100:
        hooks.append(f'Naval said: "{rep_quote}" Let me explain why this matters.')
    
    # Ensure we have exactly 5
    return hooks[:5]


def make_description(seed_label: str, neighbor_labels: List[str], citations: List[str]) -> str:
    """
    Generate YouTube video description.
    
    Args:
        seed_label: Main concept label
        neighbor_labels: Related concept labels
        citations: List of episode citations (e.g., "ep001@120s")
    
    Returns:
        Full video description
    """
    seed = seed_label.title()
    
    # Build related topics section
    related = ""
    if neighbor_labels:
        related = "\n\nRelated concepts explored:\n"
        for label in neighbor_labels[:5]:
            related += f"• {label.title()}\n"
    
    # Build timestamps section
    timestamps = "\n\nTimestamps:\n"
    time_counter = 0
    for i, citation in enumerate(citations[:8]):
        timestamp = f"{time_counter//60:02d}:{time_counter%60:02d}"
        # Extract episode from citation
        ep_match = re.match(r'(\w+)@', citation)
        ep_name = ep_match.group(1) if ep_match else f"Clip {i+1}"
        timestamps += f"{timestamp} - {ep_name}\n"
        time_counter += 20  # Assume 20 seconds per clip
    
    description = f"""In this compilation, Naval Ravikant explores {seed} through multiple perspectives and conversations.

Key insights:
• Why {seed} is fundamental to building wealth and wisdom
• The counterintuitive approach to {seed}
• How to apply {seed} in your daily life
• Common misconceptions about {seed}
{related}
{timestamps}

Original episodes from The Naval Podcast (nav.al)

#NavalRavikant #Philosophy #Wisdom #{seed.replace(' ', '')}

════════════════════

Subscribe for more Naval wisdom compilations
Follow the official Naval podcast at nav.al"""
    
    return description


def make_x_thread(seed_label: str, quotes: List[str]) -> List[str]:
    """
    Generate Twitter/X thread.
    
    Args:
        seed_label: Main concept label
        quotes: List of quotes to include
    
    Returns:
        List of tweets for thread
    """
    seed = seed_label.title()
    thread = []
    
    # Opening tweet
    thread.append(f"Naval on {seed} 🧵\n\nA collection of his best insights on this fundamental concept:")
    
    # Quote tweets (max 5)
    for i, quote in enumerate(quotes[:5], 1):
        # Truncate quote if needed for Twitter
        if len(quote) > 200:
            quote = quote[:197] + "..."
        thread.append(f"{i}/\n\n\"{quote}\"\n\n- @naval")
    
    # Closing tweet
    thread.append(f"That's {seed} according to Naval.\n\nThe key: It's not about forcing it, it's about understanding the underlying principles.\n\nWhat resonated most with you?")
    
    return thread


def make_ig_caption(seed_label: str, rep_quote: str) -> str:
    """
    Generate Instagram caption.
    
    Args:
        seed_label: Main concept label
        rep_quote: Representative quote
    
    Returns:
        Instagram caption with hashtags
    """
    seed = seed_label.title()
    
    # Truncate quote for IG if needed
    if len(rep_quote) > 150:
        rep_quote = rep_quote[:147] + "..."
    
    caption = f""""{rep_quote}"

- Naval Ravikant on {seed}

Sometimes the most profound truths are the simplest ones.

What's your take on this? 👇

•
•
•
#NavalRavikant #Naval #{seed.replace(' ', '')} #WisdomQuotes #PhilosophyQuotes #Entrepreneurship #PersonalGrowth #LifeLessons #Mindset #Success #Wisdom #ThinkDifferent #QuoteOfTheDay #Motivation #DeepThoughts"""
    
    return caption


def generate_copykit(
    seed_label: str,
    neighbor_labels: List[str],
    rep_quote: str,
    quotes: List[str],
    citations: List[str]
) -> Dict[str, Any]:
    """
    Generate complete copy kit for all platforms.
    
    Args:
        seed_label: Main concept label
        neighbor_labels: Related concept labels
        rep_quote: Representative quote for the seed
        quotes: List of selected quotes
        citations: List of episode citations
    
    Returns:
        Dictionary with all copy kit components
    """
    return {
        'titles': make_titles(seed_label, neighbor_labels, rep_quote),
        'hooks': make_hooks(seed_label, rep_quote),
        'description': make_description(seed_label, neighbor_labels, citations),
        'thread': make_x_thread(seed_label, quotes),
        'instagram': make_ig_caption(seed_label, rep_quote)
    }


def save_copykit(copykit: Dict[str, Any], output_dir: str) -> None:
    """
    Save copy kit to files.
    
    Args:
        copykit: Dictionary with copy kit components
        output_dir: Directory to save files
    """
    from pathlib import Path
    
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    
    # Save each component
    (out_path / "titles.txt").write_text('\n'.join(copykit['titles']), encoding='utf-8')
    (out_path / "hooks.txt").write_text('\n'.join(copykit['hooks']), encoding='utf-8')
    (out_path / "description.txt").write_text(copykit['description'], encoding='utf-8')
    (out_path / "thread.txt").write_text('\n\n'.join(copykit['thread']), encoding='utf-8')
    (out_path / "instagram_caption.txt").write_text(copykit['instagram'], encoding='utf-8')