"""Regressions for failed replacements and workbook transactions."""
import io
from pathlib import Path

import pandas as pd
import pytest
from sqlalchemy.engine import Connection

from backend import db

OLD = b"id,value\n1,original\n"
NEW = b"id,value\n2,replacement\n"


def workbook(**sheets):
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        for name, values in sheets.items():
            pd.DataFrame({"value": values}).to_excel(writer, sheet_name=name, index=False)
    return output.getvalue()


def assert_original(data):
    assert (data / "sample.csv").read_bytes() == OLD
    assert db.get_sample_data(table_name="sample") == [{"id": 1, "value": "original"}]


def test_filename_normalization_does_not_remove_files(isolated_storage):
    source = isolated_storage / "sample.csv"
    source.write_bytes(OLD)
    assert db.csv_filename_to_table("Sample.PDF") == "sample"
    assert source.read_bytes() == OLD


@pytest.mark.parametrize("invalid", [b'"unterminated', b"", b"x,y\n1,2\n3,4,5\n"])
def test_bad_csv_preserves_previous_dataset(isolated_storage, invalid):
    db.upload_csv(OLD, "sample.csv")
    with pytest.raises(db.UploadValidationError):
        db.upload_csv(invalid, "sample.csv")
    assert_original(isolated_storage)


def test_file_failure_rolls_back_table_replacement(isolated_storage, monkeypatch):
    db.upload_csv(OLD, "sample.csv")
    replace = db.os.replace

    def fail_install(source, target):
        if Path(source).name == "new":
            raise OSError("disk write failed")
        return replace(source, target)

    monkeypatch.setattr(db.os, "replace", fail_install)
    with pytest.raises(OSError, match="disk write"):
        db.upload_csv(NEW, "sample.csv")
    assert_original(isolated_storage)
    assert not list(isolated_storage.glob(".upload-*"))


def test_commit_failure_restores_source_and_table(isolated_storage, monkeypatch):
    db.upload_csv(OLD, "sample.csv")

    def fail_commit(self):
        raise OSError("commit failed")

    monkeypatch.setattr(Connection, "commit", fail_commit)
    with pytest.raises(OSError, match="commit failed"):
        db.upload_csv(NEW, "sample.csv")
    assert_original(isolated_storage)


def test_successful_cross_format_replacement(isolated_storage):
    db.upload_csv(OLD, "sample.csv")
    result = db.upload_text(b"replacement text", "sample.md")
    assert result["status"] == "ok"
    assert not (isolated_storage / "sample.csv").exists()
    assert (isolated_storage / "sample.md").read_bytes() == b"replacement text"
    assert db.get_sample_data(table_name="sample")[0]["content"] == "replacement text"


def test_workbook_failure_rolls_back_all_sheets(isolated_storage, monkeypatch):
    old = workbook(Sales=[1], Products=[2])
    db.upload_excel(old, "sample.xlsx")
    to_sql = pd.DataFrame.to_sql

    def fail_second(frame, name, *args, **kwargs):
        if name == "sample_products":
            raise OSError("second sheet failed")
        return to_sql(frame, name, *args, **kwargs)

    monkeypatch.setattr(pd.DataFrame, "to_sql", fail_second)
    with pytest.raises(OSError, match="second sheet"):
        db.upload_excel(workbook(Sales=[3], Products=[4]), "sample.xlsx")
    assert db.get_sample_data(table_name="sample_sales") == [{"value": 1}]
    assert db.get_sample_data(table_name="sample_products") == [{"value": 2}]
    assert (isolated_storage / "sample.xlsx").read_bytes() == old


def test_colliding_sheet_names_rejected_before_replacement(isolated_storage):
    old = workbook(Sales=[1])
    db.upload_excel(old, "sample.xlsx")
    with pytest.raises(db.UploadValidationError, match="collide"):
        db.upload_excel(workbook(**{"New Sales": [2], "New-Sales": [3]}), "sample.xlsx")
    assert (isolated_storage / "sample.xlsx").read_bytes() == old
    assert db.get_all_tables() == ["sample_sales"]


def test_column_names_remain_unique():
    frame = pd.DataFrame([[1, 2, 3, 4]], columns=["a", "a", "a_1", "!!!"])
    cleaned = db._clean_columns(frame)
    assert len(set(cleaned.columns)) == 4
    assert all(cleaned.columns)


def test_empty_text_has_stable_schema(isolated_storage):
    result = db.upload_text(b"", "empty.txt")
    assert result["row_count"] == 0
    assert set(db.get_table_schema("empty")) == {"chunk_id", "content"}


@pytest.mark.parametrize("uploader,filename", [(db.upload_pdf, "sample.pdf"),
                                               (db.upload_excel, "sample.xlsx")])
def test_invalid_replacement_format_preserves_raw_file(isolated_storage, uploader, filename):
    db.upload_csv(OLD, "sample.csv")
    with pytest.raises(db.UploadValidationError):
        uploader(b"not a document", filename)
    assert_original(isolated_storage)


def test_xls_uses_legacy_reader_and_preserves_extension(isolated_storage, monkeypatch):
    def read_excel(source, *, sheet_name, engine):
        assert engine == "xlrd"
        assert sheet_name is None
        assert source.read() == b"legacy workbook"
        return {"Sales": pd.DataFrame({"value": [1]})}

    monkeypatch.setattr(pd, "read_excel", read_excel)
    result = db.upload_excel(b"legacy workbook", "sample.xls")
    assert result["table_name"] == "sample_sales"
    assert (isolated_storage / "sample.xls").read_bytes() == b"legacy workbook"
