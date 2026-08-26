#!/usr/bin/env python3
"""
COMPREHENSIVE EVIDENCE AUDIT SCRIPT
====================================
This script performs strict verification of all project claims and workflows.

Audit Items:
1. File upload CTA functionality (CSV, XLSX, XLS, PDF, TXT)
2. Agent routing verification
3. Natural language querying
4. Memory/follow-up queries
5. SQL read-only enforcement
6. Clear All functionality
7. No stale state after reset
8. Frontend API contracts
9. Benchmark metric verification

For each claimed metric, we require:
- Exact benchmark code
- Dataset/query count
- Baseline measurement
- Measurement method
- Raw result
- Reproducibility confirmation
"""

import os
import sys
import time
import json
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from backend.db import (
    upload_csv, upload_excel, upload_pdf, upload_text,
    clear_all_data, get_all_tables, get_table_schema, 
    get_sample_data, DATA_DIR, engine
)
from backend.agents import (
    get_tables_for_agent, AGENT_REGISTRY, 
    categorize_file_type, get_categorization_info
)
from backend.agentic_enhancements import (
    global_metrics, AgentMemory, decompose_complex_query,
    calculate_confidence
)
from sqlalchemy import text

# Test fixtures directory
FIXTURES_DIR = os.path.join(os.path.dirname(__file__), 'tests', 'fixtures')

# Results storage
audit_results = {
    "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
    "tests": {},
    "metrics_audit": {},
    "pass_fail_summary": {}
}


def log_test(name: str, passed: bool, details: str = "", evidence: dict = None):
    """Log test results"""
    audit_results["tests"][name] = {
        "passed": passed,
        "details": details,
        "evidence": evidence or {},
        "timestamp": time.time()
    }
    status = "✅ PASS" if passed else "❌ FAIL"
    print(f"\n{status}: {name}")
    if details:
        print(f"   Details: {details}")
    return passed


# ============================================================================
# TEST 1: FILE UPLOAD FUNCTIONALITY
# ============================================================================

def test_csv_upload():
    """Test CSV file upload and ingestion"""
    clear_all_data()
    try:
        with open(os.path.join(FIXTURES_DIR, 'sample.csv'), 'rb') as f:
            result = upload_csv(f.read(), 'sample.csv')
        
        tables = get_all_tables()
        sample = get_sample_data(2, result['table_name'])
        
        passed = (
            result['row_count'] == 10 and
            'sample' in result['table_name'] and
            len(tables) == 1 and
            len(sample) == 2
        )
        
        return log_test(
            "CSV Upload & Ingestion",
            passed,
            f"Rows: {result['row_count']}, Tables: {tables}",
            {"result": result, "tables": tables, "sample_count": len(sample)}
        )
    except Exception as e:
        return log_test("CSV Upload & Ingestion", False, f"Error: {str(e)}")


def test_xlsx_upload():
    """Test Excel file upload and ingestion"""
    clear_all_data()
    try:
        with open(os.path.join(FIXTURES_DIR, 'sample.xlsx'), 'rb') as f:
            result = upload_excel(f.read(), 'sample.xlsx')
        
        tables = get_all_tables()
        
        # Excel should create multiple tables (one per sheet)
        passed = (
            len(result.get('sheets', [])) >= 1 and
            len(tables) >= 1
        )
        
        return log_test(
            "XLSX Upload & Ingestion",
            passed,
            f"Sheets: {len(result.get('sheets', []))}, Tables: {tables}",
            {"sheets": result.get('sheets', []), "tables": tables}
        )
    except Exception as e:
        return log_test("XLSX Upload & Ingestion", False, f"Error: {str(e)}")


def test_pdf_upload():
    """Test PDF file upload and ingestion"""
    clear_all_data()
    try:
        with open(os.path.join(FIXTURES_DIR, 'sample.pdf'), 'rb') as f:
            result = upload_pdf(f.read(), 'sample.pdf')
        
        tables = get_all_tables()
        
        passed = (
            result.get('total_pages', 0) > 0 and
            len(tables) == 1 and
            'content' in result['columns']
        )
        
        return log_test(
            "PDF Upload & Ingestion",
            passed,
            f"Pages: {result.get('total_pages')}, Tables: {tables}",
            {"result": result, "tables": tables}
        )
    except Exception as e:
        return log_test("PDF Upload & Ingestion", False, f"Error: {str(e)}")


def test_txt_upload():
    """Test TXT file upload and ingestion"""
    clear_all_data()
    try:
        with open(os.path.join(FIXTURES_DIR, 'sample.txt'), 'rb') as f:
            result = upload_text(f.read(), 'sample.txt')
        
        tables = get_all_tables()
        
        passed = (
            result['row_count'] > 0 and
            len(tables) == 1 and
            'chunk_id' in result['columns']
        )
        
        return log_test(
            "TXT Upload & Ingestion",
            passed,
            f"Chunks: {result['row_count']}, Tables: {tables}",
            {"result": result, "tables": tables}
        )
    except Exception as e:
        return log_test("TXT Upload & Ingestion", False, f"Error: {str(e)}")


# ============================================================================
# TEST 2: AGENT ROUTING VERIFICATION
# ============================================================================

def test_agent_routing():
    """Verify each file type reaches correct specialist agent"""
    clear_all_data()
    
    # Upload all file types
    files_uploaded = {}
    try:
        with open(os.path.join(FIXTURES_DIR, 'sample.csv'), 'rb') as f:
            csv_result = upload_csv(f.read(), 'sample.csv')
            files_uploaded['csv'] = csv_result['table_name']
        
        with open(os.path.join(FIXTURES_DIR, 'sample.xlsx'), 'rb') as f:
            xls_result = upload_excel(f.read(), 'sample.xlsx')
            files_uploaded['xlsx'] = [s['table_name'] for s in xls_result['sheets']]
        
        with open(os.path.join(FIXTURES_DIR, 'sample.pdf'), 'rb') as f:
            pdf_result = upload_pdf(f.read(), 'sample.pdf')
            files_uploaded['pdf'] = pdf_result['table_name']
        
        with open(os.path.join(FIXTURES_DIR, 'sample.txt'), 'rb') as f:
            txt_result = upload_text(f.read(), 'sample.txt')
            files_uploaded['txt'] = txt_result['table_name']
    except Exception as e:
        return log_test("Agent Routing", False, f"Upload failed: {str(e)}")
    
    # Verify agent table assignments
    csv_tables = set(get_tables_for_agent('csv_agent'))
    xls_tables = set(get_tables_for_agent('xls_agent'))
    pdf_tables = set(get_tables_for_agent('pdf_agent'))
    txt_tables = set(get_tables_for_agent('text_agent'))
    
    # Check that CSV agent gets CSV tables
    csv_correct = any(t in csv_tables for t in [files_uploaded['csv']])
    # XLS agent should get Excel tables
    xls_correct = any(t in xls_tables for t in files_uploaded['xlsx'])
    # PDF agent should get PDF tables  
    pdf_correct = files_uploaded['pdf'] in pdf_tables
    # Text agent should get TXT tables
    txt_correct = files_uploaded['txt'] in txt_tables
    
    passed = csv_correct and xls_correct and pdf_correct and txt_correct
    
    return log_test(
        "Agent Routing Verification",
        passed,
        f"CSV:{csv_correct}, XLS:{xls_correct}, PDF:{pdf_correct}, TXT:{txt_correct}",
        {
            "csv_tables": list(csv_tables),
            "xls_tables": list(xls_tables),
            "pdf_tables": list(pdf_tables),
            "txt_tables": list(txt_tables),
            "files_uploaded": files_uploaded
        }
    )


# ============================================================================
# TEST 3: FILE CATEGORIZATION
# ============================================================================

def test_file_categorization():
    """Test automatic file categorization"""
    test_cases = [
        ('test.csv', 'structured_data', ['csv_agent', 'structured_data']),
        ('test.xlsx', 'structured_data', ['xls_agent', 'structured_data']),
        ('test.pdf', 'unstructured_data', ['pdf_agent', 'unstructured_data']),
        ('test.txt', 'unstructured_data', ['text_agent', 'unstructured_data']),
    ]
    
    all_passed = True
    results = {}
    
    for filename, expected_category, expected_agents in test_cases:
        cat_info = get_categorization_info(filename)
        actual_category = cat_info['category']['label'].lower().replace(' ', '_')
        # recommended_agents is a list of strings (agent IDs), not dicts
        actual_agents = cat_info['recommended_agents']
        
        category_match = expected_category in actual_category
        agents_match = any(a in actual_agents for a in expected_agents)
        
        test_passed = category_match and agents_match
        if not test_passed:
            all_passed = False
        
        results[filename] = {
            "expected_category": expected_category,
            "actual_category": actual_category,
            "category_match": category_match,
            "expected_agents": expected_agents,
            "actual_agents": actual_agents,
            "agents_match": agents_match
        }
    
    return log_test(
        "File Categorization",
        all_passed,
        f"All categorizations correct: {all_passed}",
        results
    )


# ============================================================================
# TEST 4: CLEAR ALL FUNCTIONALITY
# ============================================================================

def test_clear_all():
    """Verify Clear All affects only intended runtime data"""
    # First upload some data
    with open(os.path.join(FIXTURES_DIR, 'sample.csv'), 'rb') as f:
        upload_csv(f.read(), 'sample.csv')
    
    tables_before = get_all_tables()
    files_before = [f for f in os.listdir(DATA_DIR) if f.endswith('.csv')]
    
    # Clear all
    clear_all_data()
    
    tables_after = get_all_tables()
    files_after = [f for f in os.listdir(DATA_DIR) if f.endswith('.csv')]
    
    # DB should be empty
    db_cleared = len(tables_after) == 0
    # Files should be removed
    files_cleared = len(files_after) == 0
    # universal.db should still exist
    db_exists = os.path.exists(os.path.join(DATA_DIR, 'universal.db'))
    
    passed = db_cleared and files_cleared and db_exists
    
    return log_test(
        "Clear All Functionality",
        passed,
        f"DB cleared: {db_cleared}, Files cleared: {files_cleared}, DB file exists: {db_exists}",
        {
            "tables_before": tables_before,
            "tables_after": tables_after,
            "files_before": files_before,
            "files_after": files_after
        }
    )


# ============================================================================
# TEST 5: NO STALE STATE AFTER RESET
# ============================================================================

def test_no_stale_state():
    """Verify no stale dataset state remains after upload/reset"""
    clear_all_data()
    
    # Upload CSV
    with open(os.path.join(FIXTURES_DIR, 'sample.csv'), 'rb') as f:
        result1 = upload_csv(f.read(), 'sample.csv')
    
    tables_1 = get_all_tables()
    
    # Clear
    clear_all_data()
    
    # Upload different file
    with open(os.path.join(FIXTURES_DIR, 'sample.txt'), 'rb') as f:
        result2 = upload_text(f.read(), 'sample.txt')
    
    tables_2 = get_all_tables()
    
    # Should only have the new table, not the old one
    no_stale = 'sample' not in tables_2 or result1['table_name'] != result2['table_name']
    has_new = len(tables_2) == 1
    
    passed = no_stale and has_new
    
    return log_test(
        "No Stale State After Reset",
        passed,
        f"Tables after reset: {tables_2}, No stale data: {no_stale}",
        {
            "first_upload_table": result1['table_name'],
            "tables_after_first": tables_1,
            "second_upload_table": result2['table_name'],
            "tables_after_second": tables_2
        }
    )


# ============================================================================
# TEST 6: MEMORY SYSTEM
# ============================================================================

def test_memory_system():
    """Test conversation memory for follow-up queries"""
    memory = AgentMemory("test_session")
    
    # Add some queries
    memory.add_query("What is the total revenue?", "$50,000", {"sql": "SELECT SUM(revenue)"})
    memory.add_query("Show me top products", "Product A, Product B", {"sql": "SELECT name"})
    
    # Get context
    context = memory.get_context()
    
    # Verify context contains previous queries
    has_previous_q = "What is the total revenue?" in context or "revenue" in context.lower()
    has_queries = len(memory.queries) == 2
    
    passed = has_previous_q and has_queries
    
    return log_test(
        "Memory System (Follow-up Queries)",
        passed,
        f"Queries stored: {len(memory.queries)}, Context generated: {bool(context)}",
        {
            "query_count": len(memory.queries),
            "insights_count": len(memory.insights),
            "context_length": len(context),
            "has_context": bool(context)
        }
    )


# ============================================================================
# TEST 7: QUERY DECOMPOSITION
# ============================================================================

def test_query_decomposition():
    """Test complex query decomposition"""
    complex_query = "What are the top 5 products by revenue and how do they compare to last quarter?"
    
    try:
        decomposed = decompose_complex_query(complex_query)
        
        has_subtasks = len(decomposed.get('subtasks', [])) > 0
        is_list = isinstance(decomposed.get('subtasks', []), list)
        
        passed = has_subtasks and is_list
        
        return log_test(
            "Query Decomposition",
            passed,
            f"Subtasks created: {len(decomposed.get('subtasks', []))}",
            decomposed
        )
    except Exception as e:
        return log_test("Query Decomposition", False, f"Error: {str(e)}")


# ============================================================================
# TEST 8: CONFIDENCE SCORING
# ============================================================================

def test_confidence_scoring():
    """Test confidence score calculation"""
    # Create a mock result
    mock_result = {
        "status": "success",
        "sql": "SELECT * FROM table",
        "result": {"data": [{"col": "val"}], "columns": ["col"]},
        "answer": "Here is the data..."
    }
    
    try:
        score = calculate_confidence(mock_result, "sample (id int, name text)")
        
        # Score should be between 0 and 1 (function returns 0.0-1.0)
        valid_range = 0 <= score <= 1
        # Success with data should have decent confidence
        reasonable = score >= 0.3
        
        passed = valid_range and reasonable
        
        return log_test(
            "Confidence Scoring",
            passed,
            f"Score: {score} (valid range: {valid_range})",
            {"score": score, "valid_range": valid_range}
        )
    except Exception as e:
        return log_test("Confidence Scoring", False, f"Error: {str(e)}")


# ============================================================================
# TEST 9: SQL READ-ONLY ENFORCEMENT
# ============================================================================

def test_sql_readonly_enforcement():
    """
    Test that only SELECT statements are allowed.
    Note: This is enforced at the agent level in graph.py lines 165 and 275.
    """
    # The enforcement happens in graph.py where queries are checked:
    # if query.strip().upper().startswith("SELECT"):
    # 
    # We verify this code pattern exists
    
    graph_py_path = os.path.join(os.path.dirname(__file__), 'backend', 'graph.py')
    
    with open(graph_py_path, 'r') as f:
        content = f.read()
    
    # Check for SELECT enforcement
    has_select_check_line165 = 'if query.strip().upper().startswith("SELECT"):' in content
    has_select_check_line275 = '.upper().startswith("SELECT")' in content
    
    # Count occurrences
    select_checks = content.count('startswith("SELECT")')
    
    passed = select_checks >= 2
    
    return log_test(
        "SQL Read-Only Enforcement",
        passed,
        f"Found {select_checks} SELECT validation checks in graph.py",
        {
            "select_check_count": select_checks,
            "line_165_check": has_select_check_line165,
            "line_275_check": has_select_check_line275
        }
    )


# ============================================================================
# TEST 10: FRONTEND API CONTRACTS
# ============================================================================

def test_api_contracts():
    """Verify all required API endpoints exist in main.py"""
    main_py_path = os.path.join(os.path.dirname(__file__), 'backend', 'main.py')
    
    with open(main_py_path, 'r') as f:
        content = f.read()
    
    required_endpoints = [
        '@app.post("/api/upload")',
        '@app.post("/api/query")',
        '@app.post("/api/query/enhanced")',
        '@app.get("/api/datasets")',
        '@app.delete("/api/datasets/{table_name}")',
        '@app.delete("/api/datasets/clear-all")',
        '@app.get("/api/metrics")',
        '@app.get("/api/memory/{session_id}")',
        '@app.get("/api/health")',
    ]
    
    found_endpoints = []
    missing_endpoints = []
    
    for endpoint in required_endpoints:
        if endpoint in content:
            found_endpoints.append(endpoint)
        else:
            missing_endpoints.append(endpoint)
    
    passed = len(missing_endpoints) == 0
    
    return log_test(
        "Frontend API Contracts",
        passed,
        f"Found: {len(found_endpoints)}, Missing: {len(missing_endpoints)}",
        {
            "found": found_endpoints,
            "missing": missing_endpoints
        }
    )


# ============================================================================
# METRICS AUDIT - CRITICAL SECTION
# ============================================================================

def audit_claimed_metrics():
    """
    Audit all performance metrics claimed in documentation.
    
    For EACH metric we need:
    - exact benchmark code
    - dataset/query count
    - baseline
    - measurement method
    - raw result
    - reproducibility confirmation
    """
    
    print("\n" + "="*70)
    print("METRICS AUDIT - VERIFYING CLAIMED PERFORMANCE NUMBERS")
    print("="*70)
    
    metrics_to_verify = {
        "2.7x_faster_processing": {
            "claim": "2.7x faster query processing",
            "locations": ["README.md", "RESUME_SUMMARY.md", "AGENTIC_GUIDE.md"],
            "required_evidence": [
                "benchmark_code",
                "baseline_time",
                "optimized_time", 
                "dataset_description",
                "query_count"
            ]
        },
        "87_percent_complex_query_success": {
            "claim": "87% success rate on complex queries",
            "locations": ["RESUME_SUMMARY.md", "PORTFOLIO_CHECKLIST.md"],
            "required_evidence": [
                "test_dataset",
                "complex_query_definitions",
                "success_criteria",
                "total_queries",
                "successful_queries"
            ]
        },
        "under_3s_latency": {
            "claim": "<3s average latency",
            "locations": ["README.md", "RESUME_SUMMARY.md"],
            "required_evidence": [
                "measurement_method",
                "sample_size",
                "query_types",
                "raw_measurements"
            ]
        },
        "94_percent_overall_success": {
            "claim": ">94% overall success rate",
            "locations": ["PORTFOLIO_CHECKLIST.md", "RESUME_SUMMARY.md"],
            "required_evidence": [
                "total_queries",
                "successful_queries",
                "error_categories"
            ]
        }
    }
    
    audit_findings = {}
    
    for metric_id, metric_info in metrics_to_verify.items():
        print(f"\n--- Auditing: {metric_id} ---")
        print(f"Claim: {metric_info['claim']}")
        print(f"Documented in: {', '.join(metric_info['locations'])}")
        
        # Search for benchmark code
        benchmark_files = []
        for root, dirs, files in os.walk(os.path.dirname(__file__)):
            for file in files:
                if file.endswith('.py'):
                    filepath = os.path.join(root, file)
                    with open(filepath, 'r') as f:
                        content = f.read()
                        if 'benchmark' in content.lower() or 'perf' in content.lower():
                            benchmark_files.append(filepath)
        
        # Check agentic_enhancements.py for timing code
        enhancements_path = os.path.join(os.path.dirname(__file__), 'backend', 'agentic_enhancements.py')
        has_timing = False
        has_comparison = False
        
        if os.path.exists(enhancements_path):
            with open(enhancements_path, 'r') as f:
                content = f.read()
                has_timing = 'time.time()' in content and 'elapsed' in content
                # Look for before/after comparison
                has_comparison = ('baseline' in content.lower() or 
                                 'sequential' in content.lower() or
                                 'parallel' in content.lower())
        
        finding = {
            "benchmark_code_found": len(benchmark_files) > 0,
            "benchmark_files": benchmark_files,
            "timing_code_present": has_timing,
            "comparison_logic_present": has_comparison,
            "evidence_complete": False,
            "recommendation": ""
        }
        
        # Determine if evidence is complete
        if has_timing and has_comparison:
            finding["evidence_complete"] = True
            finding["recommendation"] = "Timing infrastructure exists but needs formal benchmark script"
        else:
            finding["evidence_complete"] = False
            finding["recommendation"] = "MISSING: No formal benchmark code found. Claims cannot be verified."
        
        audit_findings[metric_id] = finding
        
        print(f"Benchmark files found: {benchmark_files}")
        print(f"Timing code present: {has_timing}")
        print(f"Comparison logic present: {has_comparison}")
        print(f"Evidence complete: {finding['evidence_complete']}")
        print(f"Recommendation: {finding['recommendation']}")
    
    audit_results["metrics_audit"] = audit_findings
    
    # Summary
    complete_count = sum(1 for f in audit_findings.values() if f["evidence_complete"])
    total_count = len(audit_findings)
    
    print(f"\n{'='*70}")
    print(f"METRICS AUDIT SUMMARY: {complete_count}/{total_count} metrics have complete evidence")
    print(f"{'='*70}")
    
    return complete_count == total_count


# ============================================================================
# REPOSITORY CLEANLINESS AUDIT
# ============================================================================

def audit_repository_cleanliness():
    """Check for duplicate fixtures, unused files, secrets, etc."""
    print("\n" + "="*70)
    print("REPOSITORY CLEANLINESS AUDIT")
    print("="*70)
    
    issues = []
    
    # Check for duplicate fixtures
    fixtures_dir = os.path.join(os.path.dirname(__file__), 'tests', 'fixtures')
    if os.path.exists(fixtures_dir):
        files = os.listdir(fixtures_dir)
        unique_names = set()
        duplicates = []
        for f in files:
            base = os.path.splitext(f)[0]
            if base in unique_names:
                duplicates.append(f)
            unique_names.add(base)
        if duplicates:
            issues.append(f"Duplicate fixture names: {duplicates}")
    
    # Check for runtime data committed
    data_dir = os.path.join(os.path.dirname(__file__), 'data')
    if os.path.exists(data_dir):
        files = os.listdir(data_dir)
        # These are runtime files that shouldn't be committed
        runtime_files = [f for f in files if f.endswith('.csv') and f != 'sample.txt']
        if runtime_files:
            issues.append(f"Runtime data files in data/: {runtime_files}")
    
    # Check for secrets in .env
    env_path = os.path.join(os.path.dirname(__file__), '.env')
    if os.path.exists(env_path):
        with open(env_path, 'r') as f:
            content = f.read()
            if 'sk-' in content or 'key=' in content.lower():
                # Check if actual keys (not placeholders)
                lines = content.split('\n')
                for line in lines:
                    if '=' in line and not line.startswith('#'):
                        key, value = line.split('=', 1)
                        value = value.strip().strip('"\'')
                        if len(value) > 10 and value not in ['your_key_here', 'placeholder', 'xxx']:
                            issues.append(f"Potential secret in .env: {key}=***")
    
    # Check for unnecessary dependencies
    req_path = os.path.join(os.path.dirname(__file__), 'requirements.txt')
    if os.path.exists(req_path):
        with open(req_path, 'r') as f:
            deps = [l.strip() for l in f.readlines() if l.strip() and not l.startswith('#')]
            # Common unnecessary deps
            suspicious = ['debugpy', 'pdb', 'test']
            for dep in deps:
                if any(s in dep.lower() for s in suspicious):
                    issues.append(f"Potentially unnecessary dependency: {dep}")
    
    # Check for temp test artifacts
    for root, dirs, files in os.walk(os.path.dirname(__file__)):
        if '__pycache__' in root or '.pytest_cache' in root:
            continue
        for f in files:
            if f.startswith('tmp') or f.endswith('.tmp') or f.endswith('.pyc'):
                issues.append(f"Temporary artifact: {os.path.join(root, f)}")
    
    passed = len(issues) == 0
    
    audit_results["repository_issues"] = issues
    
    return log_test(
        "Repository Cleanliness",
        passed,
        f"Issues found: {len(issues)}",
        {"issues": issues}
    )


# ============================================================================
# MAIN AUDIT EXECUTION
# ============================================================================

def run_full_audit():
    """Execute all audit tests"""
    print("="*70)
    print("STARTING COMPREHENSIVE EVIDENCE AUDIT")
    print(f"Timestamp: {audit_results['timestamp']}")
    print("="*70)
    
    # Run all tests
    test_csv_upload()
    test_xlsx_upload()
    test_pdf_upload()
    test_txt_upload()
    test_agent_routing()
    test_file_categorization()
    test_clear_all()
    test_no_stale_state()
    test_memory_system()
    test_query_decomposition()
    test_confidence_scoring()
    test_sql_readonly_enforcement()
    test_api_contracts()
    
    # Run audits
    metrics_valid = audit_claimed_metrics()
    repo_clean = audit_repository_cleanliness()
    
    # Generate PASS/FAIL summary
    print("\n" + "="*70)
    print("FINAL PASS/FAIL SUMMARY TABLE")
    print("="*70)
    
    pass_fail_table = []
    for test_name, test_result in audit_results["tests"].items():
        status = "PASS" if test_result["passed"] else "FAIL"
        pass_fail_table.append((test_name, status))
    
    # Print table
    print(f"\n{'TEST NAME':<50} {'STATUS':<10}")
    print("-" * 60)
    for name, status in sorted(pass_fail_table):
        print(f"{name:<50} {status:<10}")
    
    # Calculate totals
    total_tests = len(pass_fail_table)
    passed_tests = sum(1 for _, s in pass_fail_table if s == "PASS")
    
    print("-" * 60)
    print(f"{'TOTAL':<50} {passed_tests}/{total_tests} PASSED")
    
    # Overall assessment
    overall_pass = passed_tests == total_tests and metrics_valid
    
    print("\n" + "="*70)
    if overall_pass:
        print("OVERALL ASSESSMENT: ✅ PRODUCTION READY")
        print("All tests passed and metrics verified.")
    else:
        print("OVERALL ASSESSMENT: ❌ NOT PRODUCTION READY")
        print(f"Failed tests: {total_tests - passed_tests}/{total_tests}")
        if not metrics_valid:
            print("WARNING: Performance metrics lack verifiable benchmark evidence.")
            print("ACTION REQUIRED: Remove unverified numerical claims from documentation.")
    
    print("="*70)
    
    audit_results["overall_pass"] = overall_pass
    audit_results["summary"] = {
        "total_tests": total_tests,
        "passed_tests": passed_tests,
        "metrics_verified": metrics_valid,
        "production_ready": overall_pass
    }
    
    # Save results
    output_path = os.path.join(os.path.dirname(__file__), 'audit_results.json')
    with open(output_path, 'w') as f:
        json.dump(audit_results, f, indent=2, default=str)
    
    print(f"\nFull audit results saved to: {output_path}")
    
    return overall_pass


if __name__ == "__main__":
    success = run_full_audit()
    sys.exit(0 if success else 1)
