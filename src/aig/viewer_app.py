import streamlit as st
import pandas as pd
import networkx as nx
import json
from pathlib import Path
import sys
import os

# Add parent directory to path to handle both module and script execution
if __name__ == "__main__":
    # When run as a script, add the parent directory to sys.path
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from aig.editorial import load_graph, top_neighbors_by_pmi, select_best_quotes
else:
    # When imported as a module, use relative import
    from .editorial import load_graph, top_neighbors_by_pmi, select_best_quotes

st.set_page_config(
    page_title="Atomic Ideas Graph Explorer",
    page_icon="🧠",
    layout="wide"
)

st.title("🧠 Atomic Ideas Graph Explorer")
st.markdown("### Explore Naval's ideas and their connections")

# Load presets
def load_presets():
    """Load data presets from configuration file."""
    preset_file = Path("data_presets.json")
    if preset_file.exists():
        with open(preset_file, 'r') as f:
            return json.load(f)
    return None

# Default paths - now points to Naval full dataset
default_graph = "atomic_graph_naval/graph.json"
default_ideas = "atomic_graph_naval/ideas.csv"
default_clips = "atomic_graph_naval/clips.csv"

# Initialize paths in session state if not present
if 'graph_path' not in st.session_state:
    st.session_state.graph_path = default_graph
    st.session_state.ideas_path = default_ideas
    st.session_state.clips_path = default_clips

# Sidebar for file selection
with st.sidebar:
    st.header("Data Files")
    
    # Load and display presets
    presets_config = load_presets()
    if presets_config:
        st.subheader("Quick Load Presets")
        preset_names = list(presets_config['presets'].keys())
        preset_labels = [presets_config['presets'][p]['name'] for p in preset_names]
        
        selected_preset_idx = st.selectbox(
            "Choose a dataset:",
            range(len(preset_names)),
            format_func=lambda x: preset_labels[x],
            index=preset_names.index(presets_config.get('default', 'naval_full'))
        )
        
        selected_preset = preset_names[selected_preset_idx]
        preset_data = presets_config['presets'][selected_preset]
        
        st.info(preset_data['description'])
        
        if st.button("Load Preset", type="primary", use_container_width=True):
            st.session_state.graph_path = preset_data['graph']
            st.session_state.ideas_path = preset_data['ideas']
            st.session_state.clips_path = preset_data['clips']
            st.rerun()
        
        st.divider()
        st.subheader("Custom Paths")
    
    graph_path = st.text_input("Graph JSON path", value=st.session_state.graph_path)
    ideas_path = st.text_input("Ideas CSV path", value=st.session_state.ideas_path)
    clips_path = st.text_input("Clips CSV path", value=st.session_state.clips_path)
    
    st.divider()
    load_button = st.button("Load Data", type="secondary", use_container_width=True)

# Initialize session state
if 'data_loaded' not in st.session_state:
    st.session_state.data_loaded = False
    st.session_state.G = None
    st.session_state.ideas_df = None
    st.session_state.clips_df = None
    st.session_state.current_paths = None
    st.session_state.auto_load_attempted = False

# Update session state if paths changed
if graph_path != st.session_state.graph_path:
    st.session_state.graph_path = graph_path
if ideas_path != st.session_state.ideas_path:
    st.session_state.ideas_path = ideas_path
if clips_path != st.session_state.clips_path:
    st.session_state.clips_path = clips_path

# Auto-load Naval data on first run
if not st.session_state.auto_load_attempted and not st.session_state.data_loaded:
    st.session_state.auto_load_attempted = True
    # Check if Naval data exists
    if (Path(st.session_state.graph_path).exists() and 
        Path(st.session_state.ideas_path).exists() and 
        Path(st.session_state.clips_path).exists()):
        load_button = True  # Trigger automatic loading

# Load data
if load_button:
    try:
        st.session_state.G = load_graph(graph_path)
        st.session_state.ideas_df = pd.read_csv(ideas_path)
        st.session_state.clips_df = pd.read_csv(clips_path)
        st.session_state.data_loaded = True
        st.session_state.current_paths = (graph_path, ideas_path, clips_path)
        st.success(f"Data loaded successfully! Found {len(st.session_state.ideas_df)} ideas.")
    except Exception as e:
        st.error(f"Error loading data: {str(e)}")

if st.session_state.data_loaded:
    G = st.session_state.G
    ideas_df = st.session_state.ideas_df
    clips_df = st.session_state.clips_df
    
    # Main interface
    col1, col2 = st.columns([1, 2])
    
    with col1:
        st.subheader("Search Ideas")
        
        # Search box
        search_term = st.text_input("Search by label", placeholder="e.g., leverage, compounding")
        
        # Filter ideas
        if search_term:
            filtered_ideas = ideas_df[
                ideas_df['label'].str.contains(search_term, case=False, na=False)
            ].sort_values('degree_centrality', ascending=False)
        else:
            filtered_ideas = ideas_df.sort_values('degree_centrality', ascending=False).head(20)
        
        # Display filtered ideas
        st.write(f"**Found {len(filtered_ideas)} ideas**")
        
        # Make ideas clickable
        selected_idea = st.selectbox(
            "Select an idea to explore",
            options=filtered_ideas['idea_id'].tolist(),
            format_func=lambda x: ideas_df[ideas_df['idea_id'] == x]['label'].iloc[0]
        )
    
    with col2:
        if selected_idea:
            # Get selected idea details
            idea_row = ideas_df[ideas_df['idea_id'] == selected_idea].iloc[0]
            
            st.subheader(f"💡 {idea_row['label'].title()}")
            
            # Metadata
            col_a, col_b, col_c = st.columns(3)
            with col_a:
                st.metric("Centrality", f"{idea_row['degree_centrality']:.3f}")
            with col_b:
                st.metric("PMI Mean", f"{idea_row['pmi_mean']:.2f}")
            with col_c:
                st.metric("Episodes", len(idea_row['episodes'].split('|')))
            
            st.write(f"**Representative Quote:** _{idea_row['rep_quote']}_")
            st.write(f"**First Seen:** {idea_row['first_seen']} | **Last Seen:** {idea_row['last_seen']}")
            
            # Adjacent ideas
            st.subheader("🔗 Connected Ideas (by PMI)")
            neighbors = top_neighbors_by_pmi(G, selected_idea, k=5)
            
            if neighbors:
                neighbor_data = []
                for nid, pmi in neighbors:
                    nlabel = ideas_df[ideas_df['idea_id'] == nid]['label'].iloc[0]
                    neighbor_data.append({
                        'Label': nlabel,
                        'PMI Score': f"{pmi:.2f}",
                        'ID': nid
                    })
                
                neighbor_df = pd.DataFrame(neighbor_data)
                st.dataframe(neighbor_df, hide_index=True, use_container_width=True)
            
            # Best quotes
            st.subheader("📝 Best Quotes")
            all_idea_ids = [selected_idea] + [nid for nid, _ in neighbors[:3]]
            best_quotes = select_best_quotes(clips_df, all_idea_ids, n=10)
            
            if not best_quotes.empty:
                for _, quote in best_quotes.iterrows():
                    with st.expander(f"{quote['episode_id']} @ {int(quote['start_s'])}s"):
                        st.write(f"_{quote['quote']}_")
                        st.caption(f"Idea: {quote['idea_id']}")
            else:
                st.info("No quotes found for this idea.")
    
    # Statistics
    with st.sidebar:
        st.divider()
        st.subheader("📊 Graph Statistics")
        st.write(f"**Total Ideas:** {len(G.nodes)}")
        st.write(f"**Total Connections:** {len(G.edges)}")
        st.write(f"**Total Clips:** {len(clips_df)}")
        st.write(f"**Total Episodes:** {ideas_df['episodes'].str.split('|').explode().nunique()}")
        
        # Show current dataset info
        st.divider()
        st.subheader("📁 Current Dataset")
        if st.session_state.current_paths:
            current_graph, current_ideas, current_clips = st.session_state.current_paths
            st.caption(f"Graph: {current_graph}")
            st.caption(f"Ideas: {current_ideas}")
            st.caption(f"Clips: {current_clips}")

else:
    st.info("👈 Please load the data files using the sidebar to begin exploring.")
    
    # Show sample usage
    st.markdown("""
    ### How to use:
    1. Make sure you've run the build pipeline first:
       ```bash
       python -m aig.cli build --episodes data/naval/episodes.csv --transcripts data/naval/transcripts --out atomic_graph
       ```
    2. Enter the paths to your generated files in the sidebar (or use defaults)
    3. Click "Load Data" to begin exploring
    4. Search for ideas or browse the top ideas by centrality
    5. Click on an idea to see its connections and best quotes
    """)

# Footer
st.divider()
st.caption("Atomic Ideas Graph (AIG) — Built for Naval's podcast content")