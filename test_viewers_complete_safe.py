#!/usr/bin/env python3
"""
Comprehensive Testing Script for Atomic Ideas Graph Viewers
Validates both D3.js and Streamlit viewers with extensive checks
Safe version that handles missing dependencies gracefully
"""

import os
import sys
import json
import time
import subprocess
from pathlib import Path
from typing import Dict, List, Tuple, Optional, Any
import socket
from contextlib import closing
import shutil
import hashlib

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
    CYAN = '\033[96m'

# Try to import optional dependencies
try:
    import pandas as pd
    HAS_PANDAS = True
except ImportError:
    HAS_PANDAS = False

try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False

def print_header(text: str):
    """Print a header with formatting"""
    print(f"\n{Colors.HEADER}{Colors.BOLD}{'='*80}{Colors.ENDC}")
    print(f"{Colors.HEADER}{Colors.BOLD}{text.center(80)}{Colors.ENDC}")
    print(f"{Colors.HEADER}{Colors.BOLD}{'='*80}{Colors.ENDC}\n")

def print_test(test_name: str, result: bool, details: str = "", fix: str = ""):
    """Print test result with color coding and optional fix"""
    status = f"{Colors.OKGREEN}✓ PASS{Colors.ENDC}" if result else f"{Colors.FAIL}✗ FAIL{Colors.ENDC}"
    print(f"  [{status}] {test_name}")
    if details:
        prefix = "      ↳" if result else "      ✗"
        print(f"{prefix} {details}")
    if not result and fix:
        print(f"      {Colors.CYAN}➜ FIX: {fix}{Colors.ENDC}")

def print_section(text: str):
    """Print a section header"""
    print(f"\n{Colors.OKBLUE}{Colors.BOLD}{text}{Colors.ENDC}")
    print(f"{Colors.OKBLUE}{'─' * len(text)}{Colors.ENDC}")

def print_subsection(text: str):
    """Print a subsection header"""
    print(f"\n  {Colors.CYAN}{text}{Colors.ENDC}")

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

class ComprehensiveViewerTester:
    def __init__(self):
        self.project_root = Path.cwd()
        self.results = {
            "tests": [],
            "failures": [],
            "warnings": [],
            "fixes": {},
            "stats": {
                "files_checked": 0,
                "urls_tested": 0,
                "data_records": 0
            }
        }
        
    def add_test_result(self, name: str, result: bool, details: str = "", fix: str = ""):
        """Add a test result"""
        self.results["tests"].append({
            "name": name,
            "result": result,
            "details": details,
            "fix": fix
        })
        if not result:
            self.results["failures"].append(name)
            if fix:
                self.results["fixes"][name] = fix

    def test_system_requirements(self):
        """Test system requirements and dependencies"""
        print_section("1. System Requirements Check")
        
        # Check Python version
        python_version = sys.version_info
        python_ok = python_version >= (3, 7)
        self.add_test_result(
            "Python version >= 3.7",
            python_ok,
            f"Found Python {python_version.major}.{python_version.minor}.{python_version.micro}",
            "Install Python 3.7 or newer from https://python.org"
        )
        
        # Check required commands
        commands = {
            "git": "Install git from https://git-scm.com",
            "python3": "Install Python 3 from https://python.org",
            "pip3": "Install pip3 with: python3 -m ensurepip",
            "lsof": "Install lsof (usually pre-installed on macOS/Linux)"
        }
        
        for cmd, fix in commands.items():
            result = shutil.which(cmd) is not None
            self.add_test_result(
                f"Command available: {cmd}",
                result,
                "Found" if result else "Not found",
                fix
            )
        
        # Check Python packages
        print_subsection("Python Dependencies")
        packages = {
            "streamlit": "pip3 install streamlit",
            "pandas": "pip3 install pandas",
            "networkx": "pip3 install networkx",
            "plotly": "pip3 install plotly",
            "numpy": "pip3 install numpy",
            "openai": "pip3 install openai",
            "sentence_transformers": "pip3 install sentence-transformers"
        }
        
        for package, fix_cmd in packages.items():
            try:
                __import__(package)
                self.add_test_result(
                    f"Python package: {package}",
                    True,
                    "Installed"
                )
            except ImportError:
                self.add_test_result(
                    f"Python package: {package}",
                    False,
                    "Not installed",
                    fix_cmd
                )

    def test_project_structure(self):
        """Test project file structure"""
        print_section("2. Project Structure Validation")
        
        # Critical directories
        print_subsection("Core Directories")
        directories = {
            "src/aig": "Source code directory",
            "docs": "Documentation directory",
            "data": "Data directory",
            "tests": "Test directory"
        }
        
        for dir_path, description in directories.items():
            path = self.project_root / dir_path
            exists = path.exists() and path.is_dir()
            self.add_test_result(
                f"Directory exists: {dir_path}",
                exists,
                description if exists else f"Missing {description}",
                f"Create directory: mkdir -p {dir_path}"
            )
            if exists:
                self.results["stats"]["files_checked"] += 1
        
        # Critical files
        print_subsection("Essential Files")
        critical_files = {
            "docs/viewer.html": ("D3.js viewer HTML", "Copy from backup or reinstall"),
            "src/aig/viewer_app.py": ("Streamlit viewer app", "Copy from backup or reinstall"),
            "requirements.txt": ("Python dependencies list", "Create with: pip3 freeze > requirements.txt"),
            "Makefile": ("Build configuration", "Copy from backup or reinstall"),
            "data_presets.json": ("Data preset configuration", "Run: make build")
        }
        
        for file_path, (description, fix) in critical_files.items():
            path = self.project_root / file_path
            exists = path.exists()
            self.add_test_result(
                f"File exists: {file_path}",
                exists,
                description if exists else f"Missing {description}",
                fix
            )
            if exists:
                self.results["stats"]["files_checked"] += 1
                # Check file size
                size = path.stat().st_size
                if size == 0:
                    self.results["warnings"].append(f"{file_path} is empty (0 bytes)")

    def test_data_integrity(self):
        """Test data file integrity and consistency"""
        print_section("3. Data Integrity Validation")
        
        datasets = [
            ("Demo Dataset", "atomic_graph_demo"),
            ("Naval Dataset", "atomic_graph_naval"),
            ("Current Build", "atomic_graph")
        ]
        
        for dataset_name, dataset_dir in datasets:
            print_subsection(dataset_name)
            
            # Check directory exists
            dir_path = self.project_root / dataset_dir
            if not dir_path.exists():
                self.add_test_result(
                    f"{dataset_name} directory exists",
                    False,
                    f"Directory {dataset_dir} not found",
                    f"Run: make build"
                )
                continue
            
            # Check required files
            required_files = {
                "graph.json": "Graph structure data",
                "ideas.csv": "Ideas database",
                "clips.csv": "Clips database",
                "episodes.csv": "Episodes list",
                "edges.csv": "Edge relationships"
            }
            
            all_files_exist = True
            for filename, description in required_files.items():
                file_path = dir_path / filename
                exists = file_path.exists()
                
                if not exists:
                    all_files_exist = False
                    self.add_test_result(
                        f"{dataset_name}: {filename}",
                        False,
                        f"Missing {description}",
                        f"Run: make build"
                    )
                else:
                    # Validate file content
                    self.results["stats"]["files_checked"] += 1
                    if filename.endswith('.json'):
                        valid = self._validate_json_simple(file_path)
                        self.add_test_result(
                            f"{dataset_name}: {filename} valid",
                            valid,
                            f"Valid JSON" if valid else "Invalid JSON",
                            "Check JSON syntax or rebuild"
                        )
                            
                    elif filename.endswith('.csv'):
                        valid = self._validate_csv_simple(file_path)
                        self.add_test_result(
                            f"{dataset_name}: {filename} valid",
                            valid,
                            f"Valid CSV" if valid else "Invalid CSV",
                            "Check CSV format or rebuild"
                        )

    def _validate_json_simple(self, filepath: Path) -> bool:
        """Simple JSON validation without pandas"""
        try:
            with open(filepath, 'r') as f:
                json.load(f)
            return True
        except:
            return False

    def _validate_csv_simple(self, filepath: Path) -> bool:
        """Simple CSV validation"""
        try:
            with open(filepath, 'r') as f:
                # Just check if we can read the first few lines
                lines = f.readlines()[:5]
                if lines and ',' in lines[0]:
                    return True
            return False
        except:
            return False

    def test_d3_viewer(self):
        """Test D3.js viewer functionality"""
        print_section("4. D3.js Viewer Tests")
        
        # Check viewer HTML
        viewer_path = self.project_root / "docs/viewer.html"
        if not viewer_path.exists():
            self.add_test_result(
                "D3 viewer HTML exists",
                False,
                "viewer.html not found",
                "Restore from backup or reinstall"
            )
            return
        
        # Check HTML content
        with open(viewer_path, 'r') as f:
            html_content = f.read()
        
        # Check for required elements
        required_elements = [
            ("D3.js library", "d3@7", "Add D3.js script tag"),
            ("Graph container", 'id="graph"', "Add graph SVG element"),
            ("Data loader", "loadGraph", "Add graph loading function"),
            ("Force simulation", "forceSimulation", "Add D3 force simulation")
        ]
        
        for element_name, search_str, fix in required_elements:
            found = search_str in html_content
            self.add_test_result(
                f"D3 viewer has {element_name}",
                found,
                "Found" if found else "Missing",
                fix
            )
        
        # Test HTTP server
        print_subsection("HTTP Server Test")
        port = 8000
        kill_process_on_port(port)
        
        server_process = None
        try:
            # Start server
            server_process = subprocess.Popen(
                ['python3', '-m', 'http.server', str(port)],
                cwd=self.project_root,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
            )
            time.sleep(2)
            
            # Test server running
            server_ok = check_port_in_use(port)
            self.add_test_result(
                "HTTP server starts",
                server_ok,
                f"Server on port {port}" if server_ok else "Server failed to start",
                "Check if port 8000 is already in use"
            )
            
            if server_ok and HAS_REQUESTS:
                # Test viewer accessibility
                self._test_http_endpoints(port)
            elif server_ok and not HAS_REQUESTS:
                self.add_test_result(
                    "HTTP endpoint tests",
                    False,
                    "Skipped - requests module not installed",
                    "pip3 install requests"
                )
                
        except Exception as e:
            self.add_test_result(
                "HTTP server test",
                False,
                f"Error: {e}",
                "Check Python installation"
            )
        finally:
            if server_process:
                server_process.terminate()
                try:
                    server_process.wait(timeout=5)
                except:
                    pass

    def _test_http_endpoints(self, port: int):
        """Test HTTP endpoints (requires requests module)"""
        if not HAS_REQUESTS:
            return
            
        print_subsection("HTTP Endpoint Tests")
        
        endpoints = [
            ("Viewer HTML", f"http://localhost:{port}/docs/viewer.html"),
            ("Demo graph", f"http://localhost:{port}/atomic_graph_demo/graph.json"),
            ("Naval graph", f"http://localhost:{port}/atomic_graph_naval/graph.json"),
            ("Current graph", f"http://localhost:{port}/atomic_graph/graph.json")
        ]
        
        for name, url in endpoints:
            try:
                response = requests.get(url, timeout=5)
                success = response.status_code == 200
                self.add_test_result(
                    f"HTTP GET: {name}",
                    success,
                    f"Status {response.status_code}" if success else f"Failed: {response.status_code}",
                    "Check file exists and server permissions"
                )
                self.results["stats"]["urls_tested"] += 1
                
                # For JSON endpoints, validate content
                if success and url.endswith('.json'):
                    try:
                        data = response.json()
                        self.add_test_result(
                            f"JSON valid: {name}",
                            True,
                            f"{len(data)} keys"
                        )
                    except:
                        self.add_test_result(
                            f"JSON valid: {name}",
                            False,
                            "Invalid JSON response",
                            "Check file content"
                        )
                        
            except Exception as e:
                self.add_test_result(
                    f"HTTP GET: {name}",
                    False,
                    f"Request failed: {e}",
                    "Check network and server status"
                )

    def test_streamlit_viewer(self):
        """Test Streamlit viewer functionality"""
        print_section("5. Streamlit Viewer Tests")
        
        # Check viewer app
        app_path = self.project_root / "src/aig/viewer_app.py"
        if not app_path.exists():
            self.add_test_result(
                "Streamlit app exists",
                False,
                "viewer_app.py not found",
                "Restore from backup or reinstall"
            )
            return
        
        # Check app content
        with open(app_path, 'r') as f:
            app_content = f.read()
        
        # Check for required components
        required_components = [
            ("Streamlit import", "import streamlit", "Add: import streamlit as st"),
            ("NetworkX import", "import networkx", "Add: import networkx as nx"),
            ("Graph loading", "load_graph", "Add graph loading function"),
            ("Layout options", "layout", "Add layout selection"),
            ("Data presets", "data_presets", "Add preset configuration")
        ]
        
        for component_name, search_str, fix in required_components:
            found = search_str in app_content
            self.add_test_result(
                f"Streamlit app has {component_name}",
                found,
                "Found" if found else "Missing",
                fix
            )
        
        # Test data presets
        print_subsection("Data Presets Configuration")
        presets_path = self.project_root / "data_presets.json"
        if presets_path.exists():
            valid = self._validate_json_simple(presets_path)
            if valid:
                with open(presets_path, 'r') as f:
                    presets = json.load(f)
                preset_count = len(presets.get('presets', {}))
                self.add_test_result(
                    "Data presets configured",
                    preset_count > 0,
                    f"{preset_count} presets found",
                    "Add presets to data_presets.json"
                )

    def test_run_scripts(self):
        """Test run scripts"""
        print_section("6. Run Scripts Validation")
        
        scripts = {
            "run_d3_viewer.sh": "D3.js viewer launcher",
            "run_naval_viewer.sh": "Streamlit viewer launcher",
            "run_viewer.sh": "Generic viewer launcher"
        }
        
        for script_name, description in scripts.items():
            script_path = self.project_root / script_name
            
            if not script_path.exists():
                self.add_test_result(
                    f"Script exists: {script_name}",
                    False,
                    f"Missing {description}",
                    f"Create script or restore from backup"
                )
                continue
            
            # Check if executable
            is_executable = os.access(script_path, os.X_OK)
            self.add_test_result(
                f"Script executable: {script_name}",
                is_executable,
                "Executable" if is_executable else "Not executable",
                f"Run: chmod +x {script_name}"
            )
            
            # Check shebang
            with open(script_path, 'r') as f:
                first_line = f.readline().strip()
            
            has_shebang = first_line.startswith('#!')
            self.add_test_result(
                f"Script has shebang: {script_name}",
                has_shebang,
                "Valid shebang" if has_shebang else "Missing shebang",
                "Add #!/bin/bash at the beginning"
            )

    def test_urls_and_paths(self):
        """Test all URLs and data paths"""
        print_section("7. URL and Path Accessibility Tests")
        
        # Test data paths
        print_subsection("Data Path Tests")
        data_paths = [
            "data/naval/episodes.csv",
            "data/naval/transcripts/david-deutsch.txt",
            "data/naval_50/episodes.csv",
            "data/naval_all/transcripts/advances.txt",
            "data/naval_full/episodes.csv"
        ]
        
        for path_str in data_paths:
            path = self.project_root / path_str
            exists = path.exists()
            self.add_test_result(
                f"Data path: {path_str}",
                exists,
                "Accessible" if exists else "Not found",
                "Check data directory structure"
            )
            if exists:
                self.results["stats"]["files_checked"] += 1

    def generate_summary_report(self):
        """Generate comprehensive summary report"""
        print_header("TEST SUMMARY REPORT")
        
        # Calculate statistics
        total_tests = len(self.results["tests"])
        passed_tests = sum(1 for t in self.results["tests"] if t["result"])
        failed_tests = total_tests - passed_tests
        pass_rate = (passed_tests / total_tests * 100) if total_tests > 0 else 0
        
        # Summary statistics
        print(f"{Colors.BOLD}Test Results:{Colors.ENDC}")
        print(f"  Total Tests: {total_tests}")
        print(f"  Passed: {Colors.OKGREEN}{passed_tests}{Colors.ENDC}")
        print(f"  Failed: {Colors.FAIL}{failed_tests}{Colors.ENDC}")
        print(f"  Pass Rate: {Colors.OKGREEN if pass_rate >= 80 else Colors.WARNING}{pass_rate:.1f}%{Colors.ENDC}")
        
        print(f"\n{Colors.BOLD}Coverage Statistics:{Colors.ENDC}")
        print(f"  Files Checked: {self.results['stats']['files_checked']}")
        print(f"  URLs Tested: {self.results['stats']['urls_tested']}")
        print(f"  Data Records: {self.results['stats']['data_records']:,}")
        
        # Failed tests details
        if self.results["failures"]:
            print(f"\n{Colors.FAIL}{Colors.BOLD}FAILED TESTS ({len(self.results['failures'])}):{Colors.ENDC}")
            for i, failure in enumerate(self.results["failures"], 1):
                print(f"  {i}. {failure}")
        
        # Warnings
        if self.results["warnings"]:
            print(f"\n{Colors.WARNING}{Colors.BOLD}WARNINGS ({len(self.results['warnings'])}):{Colors.ENDC}")
            for i, warning in enumerate(self.results["warnings"], 1):
                print(f"  {i}. {warning}")
        
        # Actionable fixes
        if self.results["fixes"]:
            print_header("ACTIONABLE FIXES")
            
            # Group fixes by category
            fix_categories = {
                "Missing Files": [],
                "Installation": [],
                "Permissions": [],
                "Data Issues": [],
                "Configuration": [],
                "Other": []
            }
            
            for test_name, fix in self.results["fixes"].items():
                if "install" in fix.lower() or "pip" in fix.lower():
                    fix_categories["Installation"].append((test_name, fix))
                elif "mkdir" in fix.lower() or "create" in fix.lower():
                    fix_categories["Missing Files"].append((test_name, fix))
                elif "chmod" in fix.lower():
                    fix_categories["Permissions"].append((test_name, fix))
                elif "build" in fix.lower() or "make" in fix.lower():
                    fix_categories["Data Issues"].append((test_name, fix))
                elif "config" in fix.lower() or "json" in fix.lower():
                    fix_categories["Configuration"].append((test_name, fix))
                else:
                    fix_categories["Other"].append((test_name, fix))
            
            # Print fixes by category
            for category, fixes in fix_categories.items():
                if fixes:
                    print(f"\n{Colors.BOLD}{category}:{Colors.ENDC}")
                    for test_name, fix in fixes:
                        print(f"  • {Colors.CYAN}{fix}{Colors.ENDC}")
                        print(f"    (Failed: {test_name})")
        
        # Quick setup guide
        if failed_tests > 0:
            print_header("QUICK SETUP GUIDE")
            print("Run these commands in order to fix most issues:\n")
            print(f"{Colors.OKGREEN}# 1. Install Python dependencies{Colors.ENDC}")
            print("pip3 install -r requirements.txt\n")
            
            print(f"{Colors.OKGREEN}# 2. Build graph data{Colors.ENDC}")
            print("make clean && make build\n")
            
            print(f"{Colors.OKGREEN}# 3. Set script permissions{Colors.ENDC}")
            print("chmod +x run_*.sh\n")
            
            print(f"{Colors.OKGREEN}# 4. Test viewers{Colors.ENDC}")
            print("./run_d3_viewer.sh      # For D3.js viewer")
            print("./run_naval_viewer.sh   # For Streamlit viewer")
        else:
            print(f"\n{Colors.OKGREEN}{Colors.BOLD}✅ All tests passed! Both viewers are ready to use.{Colors.ENDC}\n")
            print(f"{Colors.BOLD}Launch Commands:{Colors.ENDC}")
            print(f"  D3.js Viewer:     {Colors.OKBLUE}./run_d3_viewer.sh{Colors.ENDC}")
            print(f"  Streamlit Viewer: {Colors.OKBLUE}./run_naval_viewer.sh{Colors.ENDC}")
            
            print(f"\n{Colors.BOLD}Available Datasets:{Colors.ENDC}")
            print("  • Demo Dataset (atomic_graph_demo/)")
            print("  • Naval Dataset (atomic_graph_naval/)")
            print("  • Current Build (atomic_graph/)")

    def run_all_tests(self):
        """Run all tests in sequence"""
        print_header("COMPREHENSIVE VIEWER VALIDATION TEST SUITE")
        print(f"Project Root: {self.project_root}")
        print(f"Test Time: {time.strftime('%Y-%m-%d %H:%M:%S')}")
        
        # Run test suites
        self.test_system_requirements()
        self.test_project_structure()
        self.test_data_integrity()
        self.test_d3_viewer()
        self.test_streamlit_viewer()
        self.test_run_scripts()
        self.test_urls_and_paths()
        
        # Print all test results
        print("\n" + "="*80)
        print("DETAILED TEST RESULTS")
        print("="*80)
        
        for test in self.results["tests"]:
            print_test(test["name"], test["result"], test["details"], test.get("fix", ""))
        
        # Generate report
        self.generate_summary_report()
        
        # Return exit code
        failed_count = sum(1 for t in self.results["tests"] if not t["result"])
        return 0 if failed_count == 0 else 1


def main():
    """Main entry point"""
    # Check for critical missing dependencies first
    if not HAS_PANDAS:
        print(f"{Colors.WARNING}Warning: pandas not installed. Some tests will be limited.{Colors.ENDC}")
        print(f"Install with: pip3 install pandas\n")
    
    if not HAS_REQUESTS:
        print(f"{Colors.WARNING}Warning: requests not installed. HTTP tests will be skipped.{Colors.ENDC}")
        print(f"Install with: pip3 install requests\n")
    
    tester = ComprehensiveViewerTester()
    exit_code = tester.run_all_tests()
    
    # Final message
    if exit_code == 0:
        print(f"\n{Colors.OKGREEN}✨ Success! All systems operational.{Colors.ENDC}")
    else:
        print(f"\n{Colors.WARNING}⚠️  Some tests failed. Please review the fixes above.{Colors.ENDC}")
    
    sys.exit(exit_code)


if __name__ == "__main__":
    main()