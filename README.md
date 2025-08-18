# Project: Atomic Wisdom - A Knowledge Graph of Naval Ravikant's Podcast

**A sophisticated data engineering pipeline and knowledge graph that deconstructs the wisdom of Naval Ravikant's podcasts into a network of interconnected "atomic ideas."**

This project demonstrates a robust, end-to-end system for ingesting, processing, analyzing, and visualizing unstructured audio transcript data to create a powerful tool for learning and content discovery.

---

## ✨ Key Features

*   **Automated Data Ingestion:** A bootstrapping module that automatically fetches and processes the entire Naval podcast catalog, including episodes and transcripts.
*   **Intelligent Idea Induction:** A core algorithm that segments transcripts and uses sentence embeddings (`all-MiniLM-L6-v2`) to identify and extract distinct, "atomic" ideas through greedy clustering.
*   **Knowledge Graph Construction:** Builds a graph network where ideas are nodes and their relationships (edges) are weighted by Pointwise Mutual Information (PMI), revealing the hidden thematic structure of Naval's philosophy.
*   **Content Generation Engine:** Generates editorial assets like "Index Cards" (summaries of a core idea and its neighbors) and "Cross-Cuts" (scripts for derivative content), turning insights into actionable content.
*   **Interactive Visualization:** A D3.js-based front-end to explore the graph, allowing for a visual journey through Naval's web of ideas.

## 🛠️ Technical Stack & Architecture

This project is built with a focus on a clean, modular Python backend and a lightweight web-based visualization front-end.

**Tech Stack:**
*   **Backend:** Python 3, `scikit-learn`, `pandas`, `numpy`, `sentence-transformers`, `nltk`
*   **Data Pipeline:** Custom scripts for data ingestion, NLP processing, embedding generation, and graph construction.
*   **Visualization:** D3.js, HTML, CSS, JavaScript
*   **Tooling:** `venv` for environment management, `Makefile` for task automation.

**Data Pipeline Architecture:**

```mermaid
graph TD
    A[Podcast RSS Feeds] --> B{Data Bootstrap};
    B --> C[Episodes & Transcripts];
    C --> D{Text Segmentation};
    D --> E{Sentence Embedding Generation};
    E --> F{Idea Induction & Clustering};
    F --> G[Atomic Ideas CSV];
    C --> H{Co-occurrence Analysis};
    H --> I{PMI Calculation};
    I --> J[Graph Edges CSV];
    G & J --> K{Graph Assembly};
    K --> L[graph.json];
    L --> M[D3.js Visualization];
    L --> N{Editorial Asset Generation};
    N --> O[Index Cards & Cross-Cuts];

```

## 🚀 Challenges & Solutions

**Challenge:** One of the primary challenges was to move from unstructured, lengthy transcripts to a structured set of distinct, "atomic" ideas. Simple keyword analysis would be insufficient to capture the semantic nuances of the content.

**Solution:** I implemented a multi-stage NLP pipeline.
1.  **Segmentation:** Transcripts were first segmented into individual sentences using `nltk`.
2.  **Embeddings:** Each sentence was then converted into a high-dimensional vector representation using the `all-MiniLM-L6-v2` model. This captures the semantic *meaning* rather than just the words.
3.  **Greedy Clustering:** A greedy clustering algorithm was developed to group semantically similar sentences. A new sentence is added to a cluster (an "idea") if its cosine similarity to the cluster's centroid is above a specific threshold (0.78). This approach effectively "induces" the atomic ideas from the raw text, forming the foundation of the knowledge graph.

This solution provides a robust and scalable method for knowledge extraction from unstructured text.

## 🔮 Future Enhancements

This platform is a strong foundation for a powerful knowledge exploration tool. Future development could include:

*   **Advanced Interactive UI:** Rebuilding the front-end in a modern framework like React or Svelte for enhanced interactivity, including search, filtering, and dynamic node exploration.
*   **LLM-Powered Q&A:** Integrating a Large Language Model (LLM) to create a conversational interface. This would allow users to ask questions in natural language (e.g., "What does Naval say about happiness?") and receive synthesized answers backed by specific clips and ideas from the graph (Retrieval-Augmented Generation).
*   **API for Developers:** Exposing the knowledge graph via a REST or GraphQL API to allow other developers to build applications on top of this structured data.
*   **Scalable Backend:** Migrating the data processing pipeline to a more scalable framework like Apache Spark or using cloud-based serverless functions for on-demand processing.

## ⚙️ Getting Started

For detailed setup and usage instructions, please refer to the `TECHNICAL_README.md`.

1.  **Clone the repository:**
    ```bash
    git clone https://github.com/helloprkr/naval-podcast.git
    cd naval-podcast
    ```

2.  **Set up the environment:**
    ```bash
    python -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt
    ```

3.  **Run the pipeline:**
    Follow the steps in the `TECHNICAL_README.md` to bootstrap the data and build the graph.
