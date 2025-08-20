#!/usr/bin/env python3
"""
Simple Testing Script for Atomic Ideas Graph Viewers
Tests both D3.js and Streamlit viewers without external dependencies
"""

import os
import sys
import json
import time
import subprocess
import csv
from pathlib import Path
from typing import Dict, List, Tuple, Optional
import socket
from contextlib import closing
import urllib.request
import urllib.error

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

def count_csv_rows(filepath: Path) -> Tuple[bool, int, List[str]]:
    """Count rows in CSV and get headers"""
    try:
        with open(filepath, 'r', newline='', encoding='utf-8') as f:
            reader = csv.reader(f)
            headers = next(reader, [])
            row_count = sum(1 for _ in reader)
            return True, row_count, headers
    except Exception as e:
        return False, 0, []

class SimpleViewerTester:
    def __init__(self):
        self.project_root = Path.cwd()
        self.results = {"tests": [], "failures": [], "warnings": []}
        
    def add_test(self, name: str, result: bool, details: str = ""):
        """Add a test result"""
        self.results["tests"].append({
            "name": name,
            "result": result,
            "details": details
        })
        if not result and "Missing file" in details:
            self.results["failures"].append(f"Missing file: {name}")
        elif not result:
            self.results["failures"].append(f"Failed: {name} - {details}")

    def test_file_exists(self, filepath: str, description: str) -> bool:
        """Test if a file exists"""
        path = self.project_root / filepath
        exists = path.exists()
        self.add_test(
            f"File exists: {description}",
            exists,
            str(path) if exists else f"Missing file: {filepath}"
        )
        return exists

    def test_json_valid(self, filepath: str) -> Tuple[bool, Optional[dict]]:
        """Test if JSON file is valid and return contents"""
        path = self.project_root / filepath
        try:
            with open(path, 'r') as f:
                data = json.load(f)
            self.add_test(
                f"JSON valid: {filepath}",
                True,
                f"Successfully parsed JSON with {len(data)} keys"
            )
            return True, data
        except json.JSONDecodeError as e:
            self.add_test(
                f"JSON valid: {filepath}",
                False,
                f"JSON decode error: {str(e)[:50]}..."
            )
            return False, None
        except FileNotFoundError:
            self.add_test(
                f"JSON valid: {filepath}",
                False,
                "File not found"
            )
            return False, None

    def test_csv_valid(self, filepath: str) -> Tuple[bool, int, List[str]]:
        """Test if CSV file is valid"""
        path = self.project_root / filepath
        valid, row_count, headers = count_csv_rows(path)
        if valid:
            self.add_test(
                f"CSV valid: {filepath}",
                True,
                f"{row_count} rows, {len(headers)} columns"
            )
        else:
            self.add_test(
                f"CSV valid: {filepath}",
                False,
                "Failed to read CSV"
            )
        return valid, row_count, headers

    def test_graph_structure(self, graph_data: dict, dataset_name: str) -> bool:
        """Test graph.json structure"""
        # Check required keys
        has_nodes = 'nodes' in graph_data
        has_links = 'links' in graph_data
        
        if has_nodes and has_links:
            node_count = len(graph_data['nodes'])
            link_count = len(graph_data['links'])
            
            # Check node structure
            valid_nodes = True
            if node_count > 0:
                sample_node = graph_data['nodes'][0]
                if 'id' not in sample_node or 'label' not in sample_node:
                    valid_nodes = False
            
            # Check link structure  
            valid_links = True
            if link_count > 0:
                sample_link = graph_data['links'][0]
                if 'source' not in sample_link or 'target' not in sample_link:
                    valid_links = False
            
            all_valid = valid_nodes and valid_links
            
            self.add_test(
                f"Graph structure: {dataset_name}",
                all_valid,
                f"Nodes: {node_count}, Links: {link_count}"
            )
            return all_valid
        else:
            self.add_test(
                f"Graph structure: {dataset_name}",
                False,
                "Missing nodes or links"
            )
            return False

    def test_d3_viewer(self):
        """Test D3.js viewer functionality"""
        print_section("Testing D3.js Viewer")
        
        # Check core files
        viewer_exists = self.test_file_exists("docs/viewer.html", "D3.js viewer HTML")
        script_exists = self.test_file_exists("run_d3_viewer.sh", "D3.js run script")
        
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
            self.add_test(
                "HTTP server starts",
                server_running,
                f"Server on port {port}"
            )
            
            if server_running:
                # Test viewer accessibility
                try:
                    req = urllib.request.urlopen(f"http://localhost:{port}/docs/viewer.html", timeout=5)
                    viewer_accessible = req.getcode() == 200
                    req.close()
                    self.add_test(
                        "D3 viewer accessible",
                        viewer_accessible,
                        f"HTTP {req.getcode()}"
                    )
                except Exception as e:
                    self.add_test(
                        "D3 viewer accessible",
                        False,
                        str(e)[:50]
                    )
                    
            # Cleanup
            server_process.terminate()
            server_process.wait(timeout=5)
            
        except Exception as e:
            self.add_test(
                "HTTP server test",
                False,
                f"Server error: {str(e)[:50]}"
            )

    def test_streamlit_viewer(self):
        """Test Streamlit viewer functionality"""
        print_section("Testing Streamlit Viewer")
        
        # Check core files
        app_exists = self.test_file_exists("src/aig/viewer_app.py", "Streamlit viewer app")
        script_exists = self.test_file_exists("run_naval_viewer.sh", "Streamlit run script")
        
        # Check data presets
        presets_valid, presets_data = self.test_json_valid("data_presets.json")
        if presets_valid:
            preset_count = len(presets_data.get('presets', {}))
            self.add_test(
                "Data presets configured",
                preset_count > 0,
                f"Found {preset_count} presets"
            )
        
        # Test Python imports
        try:
            result = subprocess.run(
                [sys.executable, '-c', 'import streamlit; import networkx; print("OK")'],
                capture_output=True,
                text=True,
                timeout=10
            )
            imports_ok = result.returncode == 0 and "OK" in result.stdout
            self.add_test(
                "Required Python packages",
                imports_ok,
                "streamlit and networkx available" if imports_ok else "Missing packages"
            )
        except Exception as e:
            self.add_test(
                "Required Python packages", 
                False,
                f"Import test failed: {str(e)[:50]}"
            )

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
            print(f"\n  Checking {dataset['name']}...")
            
            # Test files exist
            graph_exists = self.test_file_exists(dataset['graph'], f"{dataset['name']} graph")
            ideas_exists = self.test_file_exists(dataset['ideas'], f"{dataset['name']} ideas")
            clips_exists = self.test_file_exists(dataset['clips'], f"{dataset['name']} clips")
            
            # Test data validity
            if graph_exists:
                valid, graph_data = self.test_json_valid(dataset['graph'])
                if valid and graph_data:
                    self.test_graph_structure(graph_data, dataset['name'])
                    
            if ideas_exists:
                self.test_csv_valid(dataset['ideas'])
                
            if clips_exists:
                self.test_csv_valid(dataset['clips'])

    def generate_report(self):
        """Generate final test report"""
        print_header("TEST RESULTS SUMMARY")
        
        total_tests = len(self.results["tests"])
        passed_tests = sum(1 for t in self.results["tests"] if t["result"])
        failed_tests = total_tests - passed_tests
        
        print(f"Total Tests: {total_tests}")
        print(f"Passed: {Colors.OKGREEN}{passed_tests}{Colors.ENDC}")
        print(f"Failed: {Colors.FAIL}{failed_tests}{Colors.ENDC}")
        
        # Show all test results
        print(f"\n{Colors.BOLD}Test Details:{Colors.ENDC}")
        for test in self.results["tests"]:
            print_test(test["name"], test["result"], test["details"])
        
        if self.results["failures"]:
            print(f"\n{Colors.FAIL}{Colors.BOLD}FAILURES:{Colors.ENDC}")
            for failure in self.results["failures"]:
                print(f"  • {failure}")
                
        # Actionable fixes
        if failed_tests > 0:
            print_header("RECOMMENDED FIXES")
            
            # Check for missing files
            missing_graphs = any("atomic_graph" in f and "Missing file" in f for f in self.results["failures"])
            if missing_graphs:
                print(f"\n1. {Colors.BOLD}Missing graph data files{Colors.ENDC}")
                print(f"   Fix: {Colors.OKGREEN}Run 'make build' to generate graph data{Colors.ENDC}")
                print(f"   Or: {Colors.OKGREEN}python -m aig.cli build data/naval{Colors.ENDC}")
                
            # Check for missing packages
            missing_packages = any("Required Python packages" in t["name"] and not t["result"] 
                                 for t in self.results["tests"])
            if missing_packages:
                print(f"\n2. {Colors.BOLD}Missing Python packages{Colors.ENDC}")
                print(f"   Fix: {Colors.OKGREEN}pip install -r requirements.txt{Colors.ENDC}")
                
            # Check for server issues
            server_issues = any("HTTP server" in t["name"] and not t["result"] 
                              for t in self.results["tests"])
            if server_issues:
                print(f"\n3. {Colors.BOLD}HTTP server issues{Colors.ENDC}")
                print(f"   Fix: {Colors.OKGREEN}Kill existing processes on port 8000{Colors.ENDC}")
                print(f"        {Colors.OKGREEN}lsof -ti :8000 | xargs kill -9{Colors.ENDC}")
                
        else:
            print(f"\n{Colors.OKGREEN}{Colors.BOLD}✓ All tests passed! Both viewers are ready to use.{Colors.ENDC}")
            
        print(f"\n{Colors.BOLD}Quick Start Commands:{Colors.ENDC}")
        print(f"  • D3.js viewer: {Colors.OKBLUE}./run_d3_viewer.sh{Colors.ENDC}")
        print(f"  • Streamlit viewer: {Colors.OKBLUE}./run_naval_viewer.sh{Colors.ENDC}")
        print(f"  • Switch datasets: {Colors.OKBLUE}./switch_data.sh{Colors.ENDC}")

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
    tester = SimpleViewerTester()
    exit_code = tester.run_all_tests()
    sys.exit(exit_code)

if __name__ == "__main__":
    main()