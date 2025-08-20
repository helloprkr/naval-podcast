#!/usr/bin/env python3
"""
Comprehensive Testing Script for Atomic Ideas Graph Viewers
Tests both D3.js and Streamlit viewers for functionality and data integrity
"""

import os
import sys
import json
import time
import subprocess
import pandas as pd
import requests
from pathlib import Path
from typing import Dict, List, Tuple, Optional
import socket
from contextlib import closing

# ANSI color codes for terminal output
class Colors:
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'

def print_header(text: str):
    """Print a header with formatting"""
    print(f"\n{Colors.HEADER}{Colors.BOLD}{'='*80}{Colors.ENDC}")
    print(f"{Colors.HEADER}{Colors.BOLD}{text.center(80)}{Colors.ENDC}")
    print(f"{Colors.HEADER}{Colors.BOLD}{'='*80}{Colors.ENDC}\n")

def print_test(test_name: str, result: bool, details: str = ""):
    """Print test result with color coding"""
    status = f"{Colors.OKGREEN}PASS{Colors.ENDC}" if result else f"{Colors.FAIL}FAIL{Colors.ENDC}"
    print(f"  [{status}] {test_name}")
    if details:
        prefix = "        ✓" if result else "        ✗"
        print(f"{prefix} {details}")

def print_section(text: str):
    """Print a section header"""
    print(f"\n{Colors.OKBLUE}{Colors.BOLD}{text}{Colors.ENDC}")
    print(f"{Colors.OKBLUE}{'─' * len(text)}{Colors.ENDC}")

def find_free_port(start_port: int = 8000) -> int:
    """Find a free port starting from start_port"""
    for port in range(start_port, start_port + 100):
        with closing(socket.socket(socket.AF_INET, socket.SOCK_STREAM)) as sock:
            if sock.connect_ex(('localhost', port)) != 0:
                return port
    raise RuntimeError("No free ports found")

def check_port_in_use(port: int) -> bool:
    """Check if a port is in use"""
    with closing(socket.socket(socket.AF_INET, socket.SOCK_STREAM)) as sock:
        return sock.connect_ex(('localhost', port)) == 0

def kill_process_on_port(port: int):
    """Kill any process using the specified port"""
    try:
        # Get PIDs using the port
        result = subprocess.run(['lsof', '-ti', f':{port}'], 
                              capture_output=True, text=True)
        if result.stdout.strip():
            pids = result.stdout.strip().split('\n')
            for pid in pids:
                subprocess.run(['kill', '-9', pid], capture_output=True)
            time.sleep(1)  # Give time for process to die
    except Exception:
        pass  # lsof might not be available on all systems

class ViewerTester:
    def __init__(self):
        self.project_root = Path.cwd()
        self.results = {"tests": [], "failures": [], "warnings": []}
        
    def test_file_exists(self, filepath: str, description: str) -> bool:
        """Test if a file exists"""
        path = self.project_root / filepath
        exists = path.exists()
        self.results["tests"].append({
            "name": f"File exists: {description}",
            "result": exists,
            "details": str(path) if exists else f"File not found: {path}"
        })
        if not exists:
            self.results["failures"].append(f"Missing file: {filepath}")
        return exists

    def test_json_valid(self, filepath: str) -> Tuple[bool, Optional[dict]]:
        """Test if JSON file is valid and return contents"""
        path = self.project_root / filepath
        try:
            with open(path, 'r') as f:
                data = json.load(f)
            self.results["tests"].append({
                "name": f"JSON valid: {filepath}",
                "result": True,
                "details": f"Successfully parsed JSON with {len(data)} keys"
            })
            return True, data
        except json.JSONDecodeError as e:
            self.results["tests"].append({
                "name": f"JSON valid: {filepath}",
                "result": False,
                "details": f"JSON decode error: {e}"
            })
            self.results["failures"].append(f"Invalid JSON in {filepath}: {e}")
            return False, None
        except FileNotFoundError:
            self.results["tests"].append({
                "name": f"JSON valid: {filepath}",
                "result": False,
                "details": f"File not found"
            })
            return False, None

    def test_csv_valid(self, filepath: str) -> Tuple[bool, Optional[pd.DataFrame]]:
        """Test if CSV file is valid and return contents"""
        path = self.project_root / filepath
        try:
            df = pd.read_csv(path)
            self.results["tests"].append({
                "name": f"CSV valid: {filepath}",
                "result": True,
                "details": f"Successfully loaded CSV with {len(df)} rows and {len(df.columns)} columns"
            })
            return True, df
        except Exception as e:
            self.results["tests"].append({
                "name": f"CSV valid: {filepath}",
                "result": False,
                "details": f"CSV read error: {e}"
            })
            self.results["failures"].append(f"Invalid CSV in {filepath}: {e}")
            return False, None

    def test_graph_structure(self, graph_data: dict, dataset_name: str) -> bool:
        """Test graph.json structure"""
        required_keys = ['nodes', 'links']
        has_all_keys = all(key in graph_data for key in required_keys)
        
        if has_all_keys:
            node_count = len(graph_data['nodes'])
            link_count = len(graph_data['links'])
            
            # Check node structure
            if node_count > 0:
                sample_node = graph_data['nodes'][0]
                node_keys = set(sample_node.keys())
                required_node_keys = {'id', 'label'}
                has_required_node_keys = required_node_keys.issubset(node_keys)
            else:
                has_required_node_keys = False
                
            # Check link structure
            if link_count > 0:
                sample_link = graph_data['links'][0]
                link_keys = set(sample_link.keys())
                required_link_keys = {'source', 'target'}
                has_required_link_keys = required_link_keys.issubset(link_keys)
            else:
                has_required_link_keys = False
            
            all_valid = has_all_keys and has_required_node_keys and has_required_link_keys
            
            self.results["tests"].append({
                "name": f"Graph structure valid: {dataset_name}",
                "result": all_valid,
                "details": f"Nodes: {node_count}, Links: {link_count}"
            })
            
            if not all_valid:
                if not has_required_node_keys:
                    self.results["failures"].append(f"{dataset_name}: Missing required node keys")
                if not has_required_link_keys:
                    self.results["failures"].append(f"{dataset_name}: Missing required link keys")
                    
            return all_valid
        else:
            self.results["tests"].append({
                "name": f"Graph structure valid: {dataset_name}",
                "result": False,
                "details": f"Missing required keys: {set(required_keys) - set(graph_data.keys())}"
            })
            return False

    def test_data_consistency(self, graph_path: str, ideas_path: str, clips_path: str, dataset_name: str):
        """Test consistency between graph, ideas, and clips data"""
        # Load all data
        _, graph_data = self.test_json_valid(graph_path)
        ideas_valid, ideas_df = self.test_csv_valid(ideas_path)
        clips_valid, clips_df = self.test_csv_valid(clips_path)
        
        if graph_data and ideas_valid and clips_valid:
            # Extract idea IDs from graph nodes
            graph_idea_ids = {node['id'] for node in graph_data['nodes']}
            
            # Check if all graph node IDs exist in ideas.csv
            if 'idea_id' in ideas_df.columns:
                ideas_ids = set(ideas_df['idea_id'].astype(str))
                missing_in_ideas = graph_idea_ids - ideas_ids
                extra_in_ideas = ideas_ids - graph_idea_ids
                
                consistency = len(missing_in_ideas) == 0
                self.results["tests"].append({
                    "name": f"Graph-Ideas consistency: {dataset_name}",
                    "result": consistency,
                    "details": f"Graph nodes: {len(graph_idea_ids)}, Ideas: {len(ideas_ids)}"
                })
                
                if missing_in_ideas:
                    self.results["warnings"].append(
                        f"{dataset_name}: {len(missing_in_ideas)} graph nodes missing from ideas.csv"
                    )
                if extra_in_ideas:
                    self.results["warnings"].append(
                        f"{dataset_name}: {len(extra_in_ideas)} ideas not in graph"
                    )
            
            # Check clips reference valid ideas
            if 'idea_id' in clips_df.columns and 'idea_id' in ideas_df.columns:
                clip_idea_ids = set(clips_df['idea_id'].astype(str))
                invalid_refs = clip_idea_ids - ideas_ids
                
                refs_valid = len(invalid_refs) == 0
                self.results["tests"].append({
                    "name": f"Clips-Ideas reference validity: {dataset_name}",
                    "result": refs_valid,
                    "details": f"Total clips: {len(clips_df)}, Unique idea refs: {len(clip_idea_ids)}"
                })
                
                if invalid_refs:
                    self.results["failures"].append(
                        f"{dataset_name}: {len(invalid_refs)} clips reference non-existent ideas"
                    )

    def test_d3_viewer(self):
        """Test D3.js viewer functionality"""
        print_section("Testing D3.js Viewer")
        
        # Check viewer.html exists
        viewer_exists = self.test_file_exists("docs/viewer.html", "D3.js viewer HTML")
        
        # Check run script exists
        script_exists = self.test_file_exists("run_d3_viewer.sh", "D3.js run script")
        
        if script_exists:
            # Make script executable
            script_path = self.project_root / "run_d3_viewer.sh"
            os.chmod(script_path, 0o755)
            self.results["tests"].append({
                "name": "D3 run script is executable",
                "result": True,
                "details": "Set execute permissions"
            })
        
        # Test HTTP server
        port = 8000
        kill_process_on_port(port)
        
        try:
            # Start HTTP server
            server_process = subprocess.Popen(
                ['python3', '-m', 'http.server', str(port)],
                cwd=self.project_root,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
            )
            time.sleep(2)  # Wait for server to start
            
            # Test server is running
            server_running = check_port_in_use(port)
            self.results["tests"].append({
                "name": "HTTP server starts",
                "result": server_running,
                "details": f"Server on port {port}"
            })
            
            if server_running:
                # Test viewer accessibility
                try:
                    response = requests.get(f"http://localhost:{port}/docs/viewer.html", timeout=5)
                    viewer_accessible = response.status_code == 200
                    self.results["tests"].append({
                        "name": "D3 viewer accessible",
                        "result": viewer_accessible,
                        "details": f"HTTP {response.status_code}"
                    })
                    
                    # Test graph data accessibility
                    for graph_file in ["atomic_graph_demo/graph.json", 
                                     "atomic_graph_naval/graph.json",
                                     "atomic_graph/graph.json"]:
                        try:
                            graph_response = requests.get(f"http://localhost:{port}/{graph_file}", timeout=5)
                            graph_accessible = graph_response.status_code == 200
                            self.results["tests"].append({
                                "name": f"Graph accessible via HTTP: {graph_file}",
                                "result": graph_accessible,
                                "details": f"HTTP {graph_response.status_code}"
                            })
                        except:
                            self.results["tests"].append({
                                "name": f"Graph accessible via HTTP: {graph_file}",
                                "result": False,
                                "details": "Request failed"
                            })
                            
                except Exception as e:
                    self.results["tests"].append({
                        "name": "D3 viewer accessible",
                        "result": False,
                        "details": str(e)
                    })
                    
            # Cleanup
            server_process.terminate()
            server_process.wait(timeout=5)
            
        except Exception as e:
            self.results["tests"].append({
                "name": "HTTP server test",
                "result": False,
                "details": f"Server error: {e}"
            })
            self.results["failures"].append(f"HTTP server failed: {e}")

    def test_streamlit_viewer(self):
        """Test Streamlit viewer functionality"""
        print_section("Testing Streamlit Viewer")
        
        # Check viewer app exists
        app_exists = self.test_file_exists("src/aig/viewer_app.py", "Streamlit viewer app")
        
        # Check run script exists  
        script_exists = self.test_file_exists("run_naval_viewer.sh", "Streamlit run script")
        
        if script_exists:
            # Make script executable
            script_path = self.project_root / "run_naval_viewer.sh"
            os.chmod(script_path, 0o755)
            self.results["tests"].append({
                "name": "Streamlit run script is executable",
                "result": True,
                "details": "Set execute permissions"
            })
        
        # Check dependencies
        deps_exist = self.test_file_exists("requirements.txt", "Python requirements")
        
        # Test imports
        try:
            import streamlit
            import networkx
            import pandas
            imports_ok = True
            details = "All required packages available"
        except ImportError as e:
            imports_ok = False
            details = f"Missing package: {e.name}"
            self.results["failures"].append(f"Missing Python package: {e.name}")
            
        self.results["tests"].append({
            "name": "Python dependencies available",
            "result": imports_ok,
            "details": details
        })
        
        # Check data presets
        presets_valid, presets_data = self.test_json_valid("data_presets.json")
        if presets_valid:
            preset_count = len(presets_data.get('presets', {}))
            self.results["tests"].append({
                "name": "Data presets configured",
                "result": preset_count > 0,
                "details": f"Found {preset_count} presets"
            })

    def test_all_datasets(self):
        """Test all available datasets"""
        print_section("Testing Datasets")
        
        datasets = [
            {
                "name": "Demo Dataset",
                "graph": "atomic_graph_demo/graph.json",
                "ideas": "atomic_graph_demo/ideas.csv",
                "clips": "atomic_graph_demo/clips.csv"
            },
            {
                "name": "Naval Full Dataset", 
                "graph": "atomic_graph_naval/graph.json",
                "ideas": "atomic_graph_naval/ideas.csv",
                "clips": "atomic_graph_naval/clips.csv"
            },
            {
                "name": "Current Build",
                "graph": "atomic_graph/graph.json",
                "ideas": "atomic_graph/ideas.csv", 
                "clips": "atomic_graph/clips.csv"
            }
        ]
        
        for dataset in datasets:
            print(f"\n  Testing {dataset['name']}...")
            
            # Test files exist
            graph_exists = self.test_file_exists(dataset['graph'], f"{dataset['name']} graph")
            ideas_exists = self.test_file_exists(dataset['ideas'], f"{dataset['name']} ideas")
            clips_exists = self.test_file_exists(dataset['clips'], f"{dataset['name']} clips")
            
            # Test data validity and structure
            if graph_exists:
                valid, graph_data = self.test_json_valid(dataset['graph'])
                if valid and graph_data:
                    self.test_graph_structure(graph_data, dataset['name'])
                    
            # Test data consistency
            if graph_exists and ideas_exists and clips_exists:
                self.test_data_consistency(
                    dataset['graph'], 
                    dataset['ideas'],
                    dataset['clips'],
                    dataset['name']
                )

    def generate_report(self):
        """Generate final test report"""
        print_header("TEST RESULTS SUMMARY")
        
        total_tests = len(self.results["tests"])
        passed_tests = sum(1 for t in self.results["tests"] if t["result"])
        failed_tests = total_tests - passed_tests
        
        print(f"Total Tests: {total_tests}")
        print(f"Passed: {Colors.OKGREEN}{passed_tests}{Colors.ENDC}")
        print(f"Failed: {Colors.FAIL}{failed_tests}{Colors.ENDC}")
        
        if self.results["failures"]:
            print(f"\n{Colors.FAIL}{Colors.BOLD}FAILURES:{Colors.ENDC}")
            for failure in self.results["failures"]:
                print(f"  • {failure}")
                
        if self.results["warnings"]:
            print(f"\n{Colors.WARNING}{Colors.BOLD}WARNINGS:{Colors.ENDC}")
            for warning in self.results["warnings"]:
                print(f"  • {warning}")
                
        # Actionable fixes
        if self.results["failures"] or self.results["warnings"]:
            print_header("RECOMMENDED FIXES")
            
            fixes = []
            
            # Check for missing files
            missing_files = [f for f in self.results["failures"] if "Missing file" in f]
            if missing_files:
                fixes.append({
                    "issue": "Missing files",
                    "fix": "Run 'make build' to generate graph data files"
                })
                
            # Check for invalid JSON
            invalid_json = [f for f in self.results["failures"] if "Invalid JSON" in f]
            if invalid_json:
                fixes.append({
                    "issue": "Invalid JSON files",
                    "fix": "Check JSON syntax or regenerate with 'make build'"
                })
                
            # Check for missing dependencies
            missing_deps = [f for f in self.results["failures"] if "Missing Python package" in f]
            if missing_deps:
                fixes.append({
                    "issue": "Missing Python packages",
                    "fix": "Run 'pip install -r requirements.txt'"
                })
                
            # Check for data inconsistencies
            data_issues = [f for f in self.results["failures"] if "reference non-existent" in f]
            if data_issues:
                fixes.append({
                    "issue": "Data consistency issues",
                    "fix": "Rebuild graph with 'make clean && make build'"
                })
                
            for i, fix in enumerate(fixes, 1):
                print(f"\n{i}. {Colors.BOLD}{fix['issue']}{Colors.ENDC}")
                print(f"   Fix: {Colors.OKGREEN}{fix['fix']}{Colors.ENDC}")
                
        else:
            print(f"\n{Colors.OKGREEN}{Colors.BOLD}✓ All tests passed! Both viewers are ready to use.{Colors.ENDC}")
            print(f"\nTo run the viewers:")
            print(f"  • D3.js viewer: {Colors.OKBLUE}./run_d3_viewer.sh{Colors.ENDC}")
            print(f"  • Streamlit viewer: {Colors.OKBLUE}./run_naval_viewer.sh{Colors.ENDC}")

    def run_all_tests(self):
        """Run all tests"""
        print_header("ATOMIC IDEAS GRAPH VIEWER TEST SUITE")
        print(f"Testing from: {self.project_root}")
        
        # Run all test suites
        self.test_all_datasets()
        self.test_d3_viewer()
        self.test_streamlit_viewer()
        
        # Generate report
        self.generate_report()
        
        # Return exit code
        failed_tests = sum(1 for t in self.results["tests"] if not t["result"])
        return 0 if failed_tests == 0 else 1

def main():
    """Main entry point"""
    tester = ViewerTester()
    exit_code = tester.run_all_tests()
    sys.exit(exit_code)

if __name__ == "__main__":
    main()