"""PDF/Excel reporting and BOM; plotting stays optional."""


def make_charts(*args, **kwargs):
    from .charts import make_charts as _make_charts
    return _make_charts(*args, **kwargs)


from .bom import build_bom
from .excel_report import export_excel
from .pdf_report import export_pdf

__all__ = ["export_pdf", "export_excel", "build_bom", "make_charts"]
