"""Reporting API with optional, lazily imported backends."""


def export_pdf(*args, **kwargs):
    from .pdf_report import export_pdf as _export
    return _export(*args, **kwargs)


def export_excel(*args, **kwargs):
    from .excel_report import export_excel as _export
    return _export(*args, **kwargs)


def build_bom(*args, **kwargs):
    from .bom import build_bom as _build
    return _build(*args, **kwargs)


def make_charts(*args, **kwargs):
    from .charts import make_charts as _make
    return _make(*args, **kwargs)


__all__ = ["export_pdf", "export_excel", "build_bom", "make_charts"]
