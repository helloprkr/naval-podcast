# 🚀 Naval Atomic Ideas Graph V3 
**The Ultimate Knowledge Exploration & Content Creation Engine**

> Transform Naval Ravikant's podcast wisdom into an interactive knowledge graph with AI-powered insights, concept cards, and one-click content generation.

[![Status](https://img.shields.io/badge/Status-Production%20Ready-brightgreen)]()
[![Version](https://img.shields.io/badge/Version-3.0-blue)]()
[![Ideas](https://img.shields.io/badge/Ideas-3126-purple)]()
[![License](https://img.shields.io/badge/License-MIT-orange)]()

---

## 🌟 What Makes V3 Revolutionary

**V3 transforms this from "cool graph visualization" to "practical wisdom engine"**

### 🧠 Concept Cards - Deep Dive Into Any Idea
- **LLM-Powered Summaries**: Get rich, contextual explanations of any concept
- **Semantic Paragraphs**: Related content with timestamps and episode links
- **Adjacent Ideas**: PMI-weighted neighbors for concept exploration
- **One-Click Content**: Generate complete content packages from any node

### 🎯 Intelligent Content Creation
- **Single-Button Pipeline**: Click any graph node → Generate titles, hooks, descriptions, threads
- **Multi-Platform Optimized**: Content for YouTube, Twitter, Instagram, LinkedIn
- **Source Citations**: Every piece includes episode references and timestamps
- **Video Cross-Cuts**: Optional automated video compilation with ffmpeg

### 💬 Chat With Naval's Corpus
- **Grounded Q&A**: Ask questions and get answers with source citations
- **LLM Integration**: Works with OpenAI and Anthropic APIs
- **Extractive Fallback**: Smart fallback when no API key provided
- **12,000+ Searchable Sentences**: Full semantic search across the corpus

### 🎨 Professional UI/UX
- **Graph-Driven Workflow**: Click nodes to explore concepts
- **Real-Time Feedback**: Live status updates and progress tracking
- **Artifact Downloads**: Instant access to all generated content
- **Mobile-Responsive**: Works seamlessly across devices

---

## 🚦 Quick Start (5 Minutes)

### 1. Launch the Application
```bash
git clone https://github.com/helloprkr/naval-podcast.git
cd naval-podcast
./start.sh
```

### 2. Build Your Knowledge Graph
1. **Bootstrap**: Click "Bootstrap Catalog" to fetch Naval's podcasts
2. **Build**: Click "Build Graph" to create the knowledge network
3. **Explore**: Click any node to open its concept card
4. **Create**: Hit "Create Content from Concept" for instant content generation

### 3. Advanced Features
- **Ask Questions**: Use the chat box with your OpenAI/Anthropic API key
- **Generate Reports**: Weekly insights and graph analysis
- **Export Everything**: Download CSVs, videos, and content packages

---

## 🏗️ Architecture Overview

```mermaid
graph TD
    A[Podcast RSS] --> B[Bootstrap Module]
    B --> C[Transcript Processing]
    C --> D[Sentence Embeddings]
    D --> E[Greedy Clustering]
    E --> F[Atomic Ideas]
    F --> G[PMI Graph Construction]
    G --> H[Semantic Index]
    H --> I[Vector Store]
    I --> J[Concept Cards]
    J --> K[Content Generation]
    K --> L[Multi-Platform Assets]
    
    M[LLM APIs] --> J
    N[D3.js Graph] --> O[Interactive UI]
    O --> J
    J --> P[One-Click Pipeline]
```

---

## 🎯 Core Features Deep Dive

### **🧩 Atomic Ideas Extraction**
- **3,126 Extracted Concepts** from Naval's complete podcast catalog
- **Semantic Clustering** using `all-MiniLM-L6-v2` embeddings
- **Greedy Deduplication** with 0.78 cosine similarity threshold
- **PMI-Weighted Relationships** revealing hidden concept connections

### **📊 Knowledge Graph Analytics**
- **Centrality Scoring** to identify key concepts
- **Bridge Detection** for concepts connecting disparate topics
- **Temporal Analysis** showing evolution of ideas over time
- **Cluster Analysis** revealing thematic groupings

### **🎬 Content Creation Engine**
- **Smart Curation** with multi-factor scoring (readability, specificity, proximity)
- **Diverse Selection** ensuring temporal and episodic variety
- **Platform Optimization** for YouTube, Twitter/X, Instagram, LinkedIn
- **Video Assembly** with automated cross-cutting and transitions

### **🔍 Semantic Search & Retrieval**
- **Vector Database** with FAISS or sklearn fallback
- **Paragraph Windowing** for context-aware retrieval
- **Relevance Scoring** with cosine similarity ranking
- **Citation Tracking** with episode and timestamp references

---

## 🛠️ Technical Stack

### **Backend Pipeline**
- **Python 3.9+** with FastAPI for REST APIs
- **Sentence Transformers** for semantic embeddings
- **NetworkX** for graph operations and analytics
- **Pandas + NumPy** for data processing
- **FAISS/Scikit-Learn** for vector similarity search

### **AI Integration**
- **OpenAI GPT-4** for concept summarization and Q&A
- **Anthropic Claude** for alternative LLM processing
- **Extractive Fallback** for API-free operation
- **Embedding Models** for semantic understanding

### **Frontend Experience**
- **D3.js** for interactive graph visualization
- **Vanilla JavaScript** for responsive UI
- **CSS Grid** for professional layout
- **Real-time Updates** via WebSocket-like polling

### **Content Pipeline**
- **FFmpeg** for video processing (optional)
- **yt-dlp** for media downloads (optional)
- **Multi-format Export** (CSV, JSON, Markdown, MP4)
- **NLE Integration** for manual video editing workflows

---

## 📈 Performance & Scale

- **3,126 Ideas** processed from 50+ episodes
- **15,000+ Edges** in the knowledge graph
- **Sub-second** semantic search across full corpus
- **Real-time** concept card generation
- **Efficient Caching** with embedding persistence
- **Memory-Optimized** vector operations

---

## 🎨 User Workflows

### **Workflow 1: Concept Exploration**
1. Open the graph visualization
2. Click any interesting node (e.g., "leverage")
3. Review the auto-generated concept card
4. Explore adjacent ideas via PMI connections
5. Ask follow-up questions in the chat interface

### **Workflow 2: Content Creation**
1. Identify a compelling concept in the graph
2. Click "Create Content from Concept"
3. Download the generated content package
4. Use titles, hooks, and descriptions across platforms
5. Optional: Generate video cross-cuts for YouTube

### **Workflow 3: Research & Analysis**
1. Use the chat interface to ask specific questions
2. Review grounded answers with source citations
3. Follow citation links to original episodes
4. Generate weekly reports for trend analysis
5. Export data for external analysis

---

## 🔧 Configuration & Customization

### **Graph Parameters**
- **Threshold (τ)**: Adjust idea clustering sensitivity (default: 0.78)
- **Window (W)**: Co-occurrence analysis range (default: 5)
- **Merge Threshold**: Post-clustering consolidation (default: 0.90)

### **Curation Weights**
- **Readability**: Flesch reading ease scoring
- **Specificity**: Inverse document frequency
- **Proximity**: Semantic distance to seed concepts
- **Centrality**: Graph importance metrics
- **Length**: Optimal clip duration targeting

### **LLM Integration**
- **Provider Selection**: OpenAI, Anthropic, or extractive fallback
- **Model Configuration**: GPT-4, Claude-3.5, etc.
- **Temperature Settings**: Creativity vs. consistency balance
- **Token Limits**: Response length optimization

---

## 📊 Output Formats

### **Data Exports**
- `ideas.csv` - All extracted concepts with metadata
- `edges.csv` - Graph relationships with PMI scores
- `clips.csv` - Source sentences with timestamps
- `picks.csv` - Curated selections for content creation

### **Content Assets**
- `titles.txt` - 5 optimized title variations
- `hooks.txt` - Attention-grabbing opening lines
- `description.txt` - Platform-specific descriptions
- `thread.txt` - Twitter/X thread formatting
- `instagram_caption.txt` - Visual platform copy

### **Analytics**
- `weekly.md` - Automated insight reports
- `concepts.csv` - Searchable concept index
- `graph.json` - NetworkX-compatible graph data

---

## 🚀 Advanced Use Cases

### **Content Creators**
- Generate endless video ideas from Naval's concepts
- Create multi-platform content calendars
- Build educational course curricula
- Develop podcast episode concepts

### **Researchers**
- Analyze philosophical concept evolution
- Study idea interconnections and dependencies
- Generate citation networks for academic work
- Explore contradictions and nuances in thinking

### **Entrepreneurs**
- Extract actionable business principles
- Build mental model frameworks
- Create decision-making tools
- Develop startup ideation processes

### **Educators**
- Design philosophy and economics curricula
- Create interactive learning experiences
- Build knowledge assessment tools
- Generate discussion questions and exercises

---

## 🔮 Roadmap & Future Enhancements

### **Phase 4: Advanced Analytics**
- Sentiment analysis and stance detection
- Contradiction mapping across episodes
- Temporal concept evolution tracking
- Influence network analysis

### **Phase 5: Multi-Source Integration**
- Twitter/X thread integration
- Blog post and essay inclusion
- Book chapter processing
- Interview transcript expansion

### **Phase 6: Interactive Learning**
- Spaced repetition flashcard generation
- Quiz and assessment creation
- Progress tracking and analytics
- Personalized learning paths

### **Phase 7: Community Features**
- User-generated concept annotations
- Collaborative graph curation
- Shared learning paths
- Community discussions and insights

---

## 🤝 Contributing

We welcome contributions! Here's how to get started:

1. **Fork the repository**
2. **Create a feature branch** (`git checkout -b feature/amazing-feature`)
3. **Commit your changes** (`git commit -m 'Add amazing feature'`)
4. **Push to the branch** (`git push origin feature/amazing-feature`)
5. **Open a Pull Request**

### **Development Areas**
- NLP and embedding improvements
- UI/UX enhancements
- LLM integration optimizations
- Performance and scalability
- New content format support

---

## 📄 License & Attribution

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

**Content Attribution**: All podcast content and transcripts are from Naval Ravikant's official podcast available at [nav.al](https://nav.al). This project is for educational and research purposes.

**Technical Attribution**: Built with love using open-source tools including D3.js, NetworkX, Sentence Transformers, and FastAPI.

---

## 🙏 Acknowledgments

- **Naval Ravikant** for sharing profound wisdom through his podcast
- **The Open Source Community** for the incredible tools that make this possible
- **Research Contributors** whose papers and ideas informed our approach
- **Early Users** who provided feedback and helped refine the experience

---

## 📞 Support & Community

- **Issues**: [GitHub Issues](https://github.com/helloprkr/naval-podcast/issues)
- **Discussions**: [GitHub Discussions](https://github.com/helloprkr/naval-podcast/discussions)
- **Documentation**: [Wiki](https://github.com/helloprkr/naval-podcast/wiki)
- **Updates**: Follow project updates and releases

---

**Built with 🧠 intelligence, ⚡ performance, and 💡 insights**

*Transform knowledge into wisdom. Transform wisdom into action.*