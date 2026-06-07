from app.models.catalog import DataAsset, DataField, DataSource
from app.schemas.catalog import DataSourceCreate


def test_data_source_is_read_only_by_default():
    payload = DataSourceCreate(name="ODS Santé", source_type="SQL_SERVER")
    assert payload.is_read_only is True


def test_catalog_models_have_expected_table_names():
    assert DataSource.__tablename__ == "data_sources"
    assert DataAsset.__tablename__ == "data_assets"
    assert DataField.__tablename__ == "data_fields"
