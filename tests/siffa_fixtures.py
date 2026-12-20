"""Helpers building synthetic SI-FFA exports and records workbooks for the tests."""

from pathlib import Path

from openpyxl import Workbook

from athletics_performance.siffa import SIFFA_COLUMNS, SIFFA_NCOL


def siffa_header(with_licence: bool = True) -> str:
    """Header line of a SI-FFA export (76 columns, optional LICENCE)."""
    cols = list(SIFFA_COLUMNS)
    if with_licence:
        cols.append("LICENCE")
    return ";".join(cols)


def siffa_line(
    *,
    date="06/12/2026",
    city="LYON",
    family="PI",
    code="100",
    event="100m",
    perf="11''50",
    adj="",
    real="",
    timing="E",
    wind="",
    last="DUPONT",
    first="Anna",
    category="SE",
    sex="F",
    birth="1995",
    licence="1234567",
    club="ACE",
    relay_detail="",
    relay_cat="",
    points="",
    level="",
    origin="ACE",
    with_licence=True,
) -> str:
    """One SI-FFA export line with the usual columns filled."""
    c = [""] * SIFFA_NCOL
    c[1] = date
    c[2] = "Compet test"
    c[4] = city
    c[7] = family
    c[12] = code
    c[13] = event
    c[19] = perf
    c[21] = adj
    c[23] = real
    c[26] = timing
    c[27] = level
    c[28] = points
    c[30] = wind
    c[31] = last
    c[32] = first
    c[34] = category
    c[35] = sex
    c[36] = birth
    c[37] = licence
    c[39] = club
    c[43] = relay_cat
    c[44] = relay_detail
    if with_licence:
        c.append(origin)
    return ";".join(c)


def write_export(
    folder: Path, name: str, lines: list[str], with_licence: bool = True
) -> Path:
    """Write ``name.csv`` in *folder* with a valid header and *lines*."""
    p = Path(folder) / f"{name}.csv"
    p.write_text(
        "\n".join([siffa_header(with_licence)] + lines) + "\n", encoding="utf-8"
    )
    return p


RECORD_COLUMNS = [
    "cle",
    "epreuve",
    "sexe",
    "categorie",
    "record_existe",
    "performance",
    "perf_num",
    "perf_num_comp",
    "athlete",
    "date_record",
    "annee",
    "lieu",
    "groupe",
    "unite",
    "meilleur_si",
    "relais",
    "mixte",
    "verification",
    "date_exacte",
    "perf_note",
    "source_pdf",
]


def write_records_workbook(
    path: Path, rows: list[dict], verification: list[dict] | None = None
) -> Path:
    """Write a records workbook with sheet ``Records`` (and ``Verification``)."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Records"
    ws.append(RECORD_COLUMNS)
    for r in rows:
        ws.append([r.get(c) for c in RECORD_COLUMNS])
    if verification is not None:
        vs = wb.create_sheet("Verification")
        vs.append(["cle", "commentaire"])
        for v in verification:
            vs.append([v["cle"], v["commentaire"]])
    wb.save(path)
    return Path(path)


def record_row(**kw) -> dict:
    """A men's 100m SE record row, overridable."""
    base = dict(  # noqa: C408
        cle="k1",
        epreuve="100m",
        sexe="Homme",
        categorie="SE",
        record_existe=1,
        performance="10''50",
        perf_num=10.5,
        perf_num_comp=None,
        athlete="JEAN DUPONT",
        date_record="2019-06",
        annee=2019,
        lieu="Lyon",
        groupe="Courses",
        unite="s",
        meilleur_si="min",
        relais=0,
        mixte=0,
        verification="",
        date_exacte=None,
        perf_note=None,
        source_pdf=None,
    )
    base.update(kw)
    return base
