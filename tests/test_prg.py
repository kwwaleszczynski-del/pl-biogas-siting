import io

import numpy as np
import pytest

from biogas_siting import prg, prng

GML = """<?xml version="1.0" encoding="UTF-8"?>
<gml:FeatureCollection xmlns:gml="http://www.opengis.net/gml/3.2"
 xmlns:prg="urn:gugik:specyfikacje:gmlas:PanstowyRejestrGranic:1.0">
{members}
</gml:FeatureCollection>"""
MEMBER = """<gml:featureMember><prg:A03_Granice_gmin gml:id="{teryt}">
<prg:JPT_POWIER>{ha}</prg:JPT_POWIER><prg:JPT_KOD_JE>{teryt}</prg:JPT_KOD_JE><prg:JPT_NAZWA_>{name}</prg:JPT_NAZWA_>
<prg:geometria><gml:MultiSurface srsName="EPSG:2180"><gml:surfaceMember><gml:Surface><gml:patches><gml:PolygonPatch>
<gml:exterior><gml:LinearRing><gml:posList>{ring}</gml:posList></gml:LinearRing></gml:exterior>
</gml:PolygonPatch></gml:patches></gml:Surface></gml:surfaceMember></gml:MultiSurface></prg:geometria>
</prg:A03_Granice_gmin></gml:featureMember>"""


def ring(pts):
    return " ".join(f"{x} {y}" for x, y in pts)


# two neighbours sharing an edge with a 30 m kink, which a 500 m simplification removes on both sides
A = ring([(500_000, 400_000), (510_000, 400_000), (510_030, 405_000), (510_000, 410_000), (500_000, 410_000), (500_000, 400_000)])
B = ring([(510_000, 400_000), (520_000, 400_000), (520_000, 410_000), (510_000, 410_000), (510_030, 405_000), (510_000, 400_000)])


def test_read_simplify_encode_roundtrip():
    members = [MEMBER.format(teryt="0201011", ha=10000, name="A", ring=A),
               MEMBER.format(teryt="0201022", ha=10000, name="B", ring=B)]
    g = prg.read_gminas(io.BytesIO(GML.format(members="\n".join(members)).encode("utf-8")))
    assert g["teryt"].tolist() == ["0201011", "0201022"]
    assert g["area_km2"].tolist() == [100.0, 100.0]
    s = prg.simplify(list(g["geometry"]), tolerance=500.0)
    assert len(s[0].exterior.coords) == 5 and len(s[1].exterior.coords) == 5   # the kink is gone on both sides
    assert s[0].intersection(s[1]).area == pytest.approx(0.0, abs=1e-6)   # no overlap
    assert s[0].union(s[1]).area == pytest.approx(2e8, rel=1e-3)          # and no gap
    enc = prg.encode(s[0])
    ring = prg.decode(enc)[0][0]
    xy = np.asarray(s[0].exterior.coords)
    lon, lat = prng.to_lonlat(xy[:, 0], xy[:, 1])
    assert np.abs(ring[:, 0] - np.round(lat, 4)).max() < 1e-9
    assert np.abs(ring[:, 1] - np.round(lon, 4)).max() < 1e-9
