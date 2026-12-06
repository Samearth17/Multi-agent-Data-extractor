"""Exercise the real upload routes without invoking external LLM providers."""
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from starlette.datastructures import UploadFile
from starlette.exceptions import HTTPException

from backend import db, main


@pytest.fixture
def client(monkeypatch):
    def unexpected_analysis(*args, **kwargs):
        raise AssertionError("Upload tests must never call an LLM")

    monkeypatch.setattr(main, "run_parallel_analysis", unexpected_analysis)
    return TestClient(main.app)


@pytest.mark.parametrize("route", ["/api/upload", "/api/upload-and-analyze?analyze=false",
                                   "/api/agent/upload"])
def test_invalid_upload_returns_422_and_preserves_previous(client, isolated_storage, route):
    source = b"id,value\n1,original\n"
    db.upload_csv(source, "sample.csv")
    response = client.post(route, files={"file": ("sample.csv", b'"unterminated', "text/csv")})
    assert response.status_code == 422
    assert (isolated_storage / "sample.csv").read_bytes() == source
    assert db.get_sample_data(table_name="sample") == [{"id": 1, "value": "original"}]


@pytest.mark.parametrize("route", ["/api/upload", "/api/upload-and-analyze?analyze=false",
                                   "/api/agent/upload"])
def test_valid_upload_returns_documented_contract(client, route):
    response = client.post(route, files={"file": ("sample.csv", b"id,value\n1,new\n", "text/csv")})
    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "ok"
    assert result["row_count"] == 1
    assert result["table_name"] == "sample"
    assert result["categorization"]


def test_clear_all_uses_static_route(client, isolated_storage):
    db.upload_csv(b"id\n1\n", "sample.csv")
    response = client.delete("/api/datasets/clear-all")
    assert response.status_code == 200
    assert db.get_all_tables() == []
    assert not (isolated_storage / "sample.csv").exists()


def test_missing_filename_is_a_client_error(client):
    response = client.post("/api/upload", files={"file": ("", b"anything")})
    assert response.status_code in (400, 422)


@pytest.mark.parametrize("endpoint", [main.upload_endpoint, main.upload_and_analyze_endpoint,
                                      main.agent_upload_endpoint])
def test_upload_reads_only_up_to_size_limit(endpoint):
    import asyncio

    class BoundedUpload(UploadFile):
        async def read(self, size=-1):
            assert size == 50 * 1024 * 1024 + 1
            return b"x" * size

    file = BoundedUpload(BytesIO(), filename="sample.csv")
    with pytest.raises(HTTPException) as exc:
        asyncio.run(endpoint(file=file))
    assert exc.value.status_code == 413


def test_workbook_sheets_route_to_excel_agent(client, isolated_storage):
    import pandas as pd
    from backend.agents import get_tables_for_agent

    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        pd.DataFrame({"value": [1]}).to_excel(writer, sheet_name="Sales", index=False)
    db.upload_excel(output.getvalue(), "Quarterly Report.xlsx")
    assert get_tables_for_agent("xls_agent") == ["quarterly_report_sales"]
