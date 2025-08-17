#!/usr/bin/env python3
"""Launch the Atomic Ideas Graph viewer for Naval's podcast data."""

import os
import webbrowser
import http.server
import socketserver
import threading
import time

# Configuration
PORT = 8000
GRAPH_PATH = "atomic_graph_naval/graph.json"

def serve_docs():
    """Serve the docs directory for the D3.js viewer."""
    os.chdir('docs')
    handler = http.server.SimpleHTTPRequestHandler
    with socketserver.TCPServer(("", PORT), handler) as httpd:
        print(f"Server running at http://localhost:{PORT}/")
        httpd.serve_forever()

if __name__ == "__main__":
    print("🚀 Launching Naval Podcast Atomic Ideas Graph Viewer...")
    print(f"📊 Graph data: {GRAPH_PATH}")
    
    # Check if graph exists
    if not os.path.exists(GRAPH_PATH):
        print(f"❌ Error: Graph file not found at {GRAPH_PATH}")
        print("Please run the build pipeline first.")
        exit(1)
    
    # Start the server in a background thread
    server_thread = threading.Thread(target=serve_docs, daemon=True)
    server_thread.start()
    
    # Give the server a moment to start
    time.sleep(1)
    
    # Open the viewer
    viewer_url = f"http://localhost:{PORT}/viewer.html?data=../atomic_graph_naval/graph.json"
    print(f"🌐 Opening viewer at: {viewer_url}")
    webbrowser.open(viewer_url)
    
    print("\n✨ Viewer launched! Press Ctrl+C to stop the server.")
    
    try:
        # Keep the main thread alive
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n👋 Shutting down server...")