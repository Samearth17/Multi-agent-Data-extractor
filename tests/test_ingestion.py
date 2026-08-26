"""
Test suite for file ingestion pipeline.
Tests CSV, Excel, PDF, and TXT file parsing.
"""
import os
import sys
import pytest

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.db import (
    upload_csv, upload_excel, upload_pdf, upload_text,
    get_all_tables, get_table_schema, get_sample_data,
    clear_all_data, DATA_DIR
)

FIXTURES_DIR = os.path.join(os.path.dirname(__file__), 'fixtures')


@pytest.fixture(autouse=True)
def clean_db_before_test():
    """Clean database before each test."""
    clear_all_data()
    yield
    clear_all_data()


class TestCSVIngestion:
    """Test CSV file ingestion."""
    
    def test_valid_csv_upload(self):
        """Test uploading a valid CSV file."""
        fixture_path = os.path.join(FIXTURES_DIR, 'sample.csv')
        with open(fixture_path, 'rb') as f:
            result = upload_csv(f.read(), 'sample.csv')
        
        assert result['status'] != 'error'
        assert 'sample' in result['table_name']
        assert result['row_count'] == 10
        assert 'id' in result['columns']
        assert 'name' in result['columns']
        assert 'category' in result['columns']
        assert 'price' in result['columns']
    
    def test_csv_schema_detection(self):
        """Test that CSV schema is correctly detected."""
        fixture_path = os.path.join(FIXTURES_DIR, 'sample.csv')
        with open(fixture_path, 'rb') as f:
            result = upload_csv(f.read(), 'sample.csv')
        
        tables = get_all_tables()
        assert len(tables) > 0
        
        schema = get_table_schema(tables[0])
        assert 'id' in schema
        assert 'price' in schema
    
    def test_csv_data_query(self):
        """Test that uploaded CSV data can be queried."""
        fixture_path = os.path.join(FIXTURES_DIR, 'sample.csv')
        with open(fixture_path, 'rb') as f:
            result = upload_csv(f.read(), 'sample.csv')
        
        sample = get_sample_data(5, result['table_name'])
        assert len(sample) <= 5
        assert len(sample) > 0
        assert 'name' in sample[0]


class TestExcelIngestion:
    """Test Excel file ingestion."""
    
    def test_valid_xlsx_upload(self):
        """Test uploading a valid XLSX file."""
        fixture_path = os.path.join(FIXTURES_DIR, 'sample.xlsx')
        with open(fixture_path, 'rb') as f:
            result = upload_excel(f.read(), 'sample.xlsx')
        
        assert result['status'] != 'error'
        assert 'sheets' in result
        assert len(result['sheets']) == 2  # Sales and Products sheets
        
        sheet_names = [s['sheet'] for s in result['sheets']]
        assert 'Sales' in sheet_names
        assert 'Products' in sheet_names
    
    def test_excel_multiple_sheets(self):
        """Test that multiple Excel sheets are created as separate tables."""
        fixture_path = os.path.join(FIXTURES_DIR, 'sample.xlsx')
        with open(fixture_path, 'rb') as f:
            result = upload_excel(f.read(), 'sample.xlsx')
        
        tables = get_all_tables()
        # Should have at least 2 tables (one per sheet)
        assert len(tables) >= 2


class TestPDFIngestion:
    """Test PDF file ingestion."""
    
    def test_valid_pdf_upload(self):
        """Test uploading a valid PDF file."""
        fixture_path = os.path.join(FIXTURES_DIR, 'sample.pdf')
        with open(fixture_path, 'rb') as f:
            result = upload_pdf(f.read(), 'sample.pdf')
        
        assert result['status'] != 'error'
        assert 'total_pages' in result
        assert result['total_pages'] == 2
        assert 'content' in result['columns']
        assert 'page_number' in result['columns']
    
    def test_pdf_text_extraction(self):
        """Test that PDF text is extracted."""
        fixture_path = os.path.join(FIXTURES_DIR, 'sample.pdf')
        with open(fixture_path, 'rb') as f:
            result = upload_pdf(f.read(), 'sample.pdf')
        
        tables = get_all_tables()
        assert len(tables) > 0
        
        sample = get_sample_data(2, tables[0])
        assert len(sample) > 0
        # Check that content field exists
        assert 'content' in sample[0]


class TestTextIngestion:
    """Test TXT file ingestion."""
    
    def test_valid_txt_upload(self):
        """Test uploading a valid TXT file."""
        fixture_path = os.path.join(FIXTURES_DIR, 'sample.txt')
        with open(fixture_path, 'rb') as f:
            result = upload_text(f.read(), 'sample.txt')
        
        assert result['status'] != 'error'
        assert 'row_count' in result
        assert result['row_count'] > 0
        assert 'content' in result['columns']
    
    def test_txt_chunking(self):
        """Test that long text files are chunked properly."""
        fixture_path = os.path.join(FIXTURES_DIR, 'sample.txt')
        with open(fixture_path, 'rb') as f:
            result = upload_text(f.read(), 'sample.txt')
        
        # Text should be chunked into manageable pieces
        assert result['row_count'] > 0
        assert result['row_count'] <= 20  # Reasonable chunk count


class TestMalformedFiles:
    """Test handling of malformed files."""
    
    def test_malformed_csv_handling(self):
        """Test that malformed CSV is handled gracefully."""
        fixture_path = os.path.join(FIXTURES_DIR, 'malformed.csv')
        with open(fixture_path, 'rb') as f:
            # Should not raise an exception
            result = upload_csv(f.read(), 'malformed.csv')
        
        # Should still create a table even with some bad rows
        assert 'table_name' in result
        tables = get_all_tables()
        assert len(tables) > 0


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
