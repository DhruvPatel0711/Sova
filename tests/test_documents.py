import pytest

from sova.documents import Document, FieldSpec, Unreadable, extract, parse, parse_date, parse_money, read
from sova.tasks import load_preset
from tests.samples import make

SPECS = load_preset("invoices")["fields"]


def fields(text, ocr=False):
    return {f.name: f for f in extract(Document(text, ocr), SPECS)}


@pytest.mark.parametrize("text, dates", [
    ("2026-12-03", ["2026-12-03"]), ("3 Dec 2026", ["2026-12-03"]), ("December 3rd, 2026", ["2026-12-03"]), ("03.12.2026", ["2026-12-03"]),
    ("25/12/2026", ["2026-12-25"]), ("03/12/2026", ["2026-03-12", "2026-12-03"]), ("05/05/2026", ["2026-05-05"]), ("2026-13-40", []), ("31 Feb 2026", []), ("soon", []), ("12/2026", [])])
def test_dates(text, dates):
    assert [d.isoformat() for d in parse_date(text)] == dates


@pytest.mark.parametrize("text, want", [
    ("$1,284.50", ("1284.50", "$", False)), ("USD 96.00", ("96.00", "USD", False)), ("1.284,50 €", ("1284.50", "€", False)), ("₹1,28,450.00", ("128450.00", "₹", False)),
    ("1 284,50 EUR", ("1284.50", "EUR", True)), ("3 96.00", ("3.00", None, True)), ("5 items", ("5.00", None, True)), ("1'284.50", ("1284.50", None, False)), ("-5.00", ("-5.00", None, False)), ("96", ("96.00", None, False)), ("1,284", ("1284.00", None, True)), ("1,284,500", ("1284500.00", None, False)),
    ("1.2.3", None), ("n/a", None), ("12abc", None)])
def test_money(text, want):
    assert parse_money(text) == want


def test_unclear_values_are_never_guessed():
    f = fields("Vendor: A\nVendor: B\nDate: 03/12/2026\nTotal: 1,284")
    assert all(f[k].value is None and f[k].review for k in ("vendor", "number", "date", "total"))
    assert "2026-03-12 or 2026-12-03" in f["date"].review


def test_lookalike_labels_do_not_count():
    f = fields("Subtotal: 5.00\nSub Total: 6.00\nTotal Tax: 7.00\nDue Date: 2026-01-01\nVendor management is great\nDate of birth: 1990-01-01")
    assert all(v.review == "not found" for v in f.values())


def test_layouts():
    f = fields("From: Acme Ltd Date: 2026-12-03 Total: 5.00\nInvoice No\nINV-7")
    assert (f["vendor"].value, f["number"].value) == ("Acme Ltd", "INV-7")


def test_everything_read_by_ocr_needs_review():
    f = fields("Vendor: Acme\nInvoice No: 1\nDate: 2026-12-03\nTotal: 5.00", ocr=True)
    assert all(v.value and v.review == "read from an image" for v in f.values())


def test_other_kinds_of_document_need_no_new_code():
    specs = [FieldSpec(name="patient", labels=["Patient"]), FieldSpec(name="visit", type="date", labels=["Visit"])]
    assert [f.value for f in extract(Document("Patient: Ada\nVisit: 5 May 2026"), specs)] == ["Ada", "2026-05-05"]


def test_typed_values():
    assert parse("date", "3 Dec 2026") == ("2026-12-03", None) and parse("date", "03/12/2026") is None
    assert parse("money", "$5") == ("5.00", "$") and parse("money", "1,284") is None and parse("text", " ") is None


@pytest.mark.parametrize("name", ["a.pdf", "a.docx", "a.xlsx", "a.pptx", "a.png", "a.jpg"])
def test_broken_files_are_reported(tmp_path, name):
    p = tmp_path / name; p.write_bytes(b"not really")
    with pytest.raises(Unreadable):
        read(p)


def test_powerpoint(tmp_path):
    import pptx
    d = pptx.Presentation(); s = d.slides.add_slide(d.slide_layouts[5]); s.shapes.title.text = "Vendor: Acme"; d.save(tmp_path / "a.pptx")
    assert "Vendor: Acme" in read(tmp_path / "a.pptx").text


def test_field_accuracy(tmp_path):
    """Criterion 2. At least 95% for text documents and 90% for clean images, and nothing wrong passes unmarked."""
    right, total, bad = {True: 0, False: 0}, {True: 0, False: 0}, []
    for path, want in make(tmp_path).items():
        doc = read(path)
        for got, value in zip(extract(doc, SPECS), want):
            total[doc.ocr] += 1; right[doc.ocr] += got.value == value
            if got.value != value:
                bad.append((path.name, got, value))
                assert got.review, "a wrong value was not marked for review"
            assert not doc.ocr or got.review
    print("\ntext", right[False], "/", total[False], "images", right[True], "/", total[True], *bad, sep="\n ")
    assert right[False] >= .95 * total[False] and right[True] >= .90 * total[True]


@pytest.mark.parametrize("name, right, text", [
    ("number", "INV-1", "Invoice Number\tDue Date\tTerms\nINV-1\t2027-01-31\tNet 30"),
    ("vendor", "Acme", "Supplier\tContact\nAcme\tJohn"),
    ("vendor", "Acme", "Date\tSupplier\tContact\n2026-12-01\tAcme"),
    ("total", "96.00", "Total\t2\t$96.00"),
    ("total", "96.00", "Total: 2\t$96.00"),
    ("total", "96.00", "Total 3 96.00"),
    ("total", "960.00", "Total 3 960.00"),
    ("total", "50.00", "Total: 5 items"),
    ("total", "500.00", "Item\tQty\tTotal\nWidget\t2\t96.00\nBalance\t500.00"),
])
def test_tables_never_give_a_wrong_value_unmarked(name, right, text):
    f = fields(text)[name]
    assert f.value == right or f.review


def test_line_items_do_not_hide_the_real_total():
    f = fields("Item\tQty\tTotal\nWidget\t2\t96.00\nGadget\t1\t4.00\nTotal: $100.00")
    assert (f["total"].value, f["total"].review) == ("100.00", None)


def test_any_file_that_holds_text_can_be_read(tmp_path):
    for name, data, want in (("a.txt", "caf\u00e9".encode(), "caf\u00e9"), ("b.log", "caf\u00e9".encode("cp1252"), "caf\u00e9"), ("c.txt", "caf\u00e9".encode("utf-16"), "caf\u00e9"), ("d", b"x", "x")):
        (tmp_path / name).write_bytes(data)
        assert read(tmp_path / name).text == want
    (tmp_path / "e.exe").write_bytes(b"MZ\0\0")
    with pytest.raises(Unreadable):
        read(tmp_path / "e.exe")
