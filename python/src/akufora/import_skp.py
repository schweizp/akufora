# SPDX-License-Identifier: GPL-3.0-or-later
"""Import von SketchUp-Dateien (.skp), Pflichtenheft F01.

Optional: Das Lesen uebernimmt die freie Bibliothek openskp (MIT), zu installieren mit
`pip install akufora[skp]`. Ohne sie bleibt der Weg ueber OBJ (`lade_obj`). Danach laeuft
dieselbe Aufbereitung wie bei OBJ, siehe `import_obj`.

Ausgeblendetes wird nicht importiert: weder ausgeblendete Flaechen und Gruppen noch Gruppen und
Komponenten auf einem ausgeblendeten Tag.
"""

from collections.abc import Mapping
from pathlib import Path

import numpy as np

from akufora.geometrie import Material, Raum
from akufora.import_obj import baue_raum, y_nach_z


def lade_skp(pfad: str | Path, materialien: Mapping[str, Material]) -> Raum:
    """Raum aus einer SketchUp-Datei; danach `Raum.pruefe` aufrufen.

    materialien: Zuordnung vom Materialnamen in SketchUp, "" fuer Flaechen ohne Material. Je
    Flaeche gilt das Material der Seite, die zur Luft zeigt, ersatzweise das der anderen Seite.
    """
    return baue_raum(*_lies(Path(pfad)), materialien)


def _oeffne(pfad: Path):
    try:
        from openskp import SkpFile
    except ImportError as fehler:
        raise ImportError(
            "Für SketchUp-Dateien fehlt openskp: pip install akufora[skp]. "
            "Alternativ in SketchUp als OBJ exportieren und lade_obj verwenden."
        ) from fehler

    if not pfad.is_file():
        raise FileNotFoundError(pfad)
    try:
        return SkpFile.open(str(pfad)).build_scene(include_curve_sets=False)
    except Exception as fehler:  # fremder Parser, bei beschaedigten Dateien beliebige Fehler
        raise ValueError(f"{pfad.name} ist nicht lesbar: {fehler}") from fehler


def _lies(pfad: Path):
    """Punkte in m (z nach oben), Dreiecke, Material (vorn, hinten) und Gruppenname je Dreieck."""
    szene = _oeffne(pfad)
    from openskp.scene import world_positions

    punkte, nummern = [], {}
    # Vorder- und Rueckseite derselben Flaeche liefert openskp als getrennte Dreiecke mit
    # entgegengesetztem Umlaufsinn, eine unbemalte Rueckseite nur in Sonderfaellen.
    vorn: list[tuple[tuple[int, ...], str, str]] = []
    hinten: dict[frozenset, str] = {}
    for teil in szene.surface_primitives:
        gruppe = szene.mesh_index.get(teil.geom_name)
        if gruppe is not None and szene.layer_hidden.get(gruppe.layer, False):
            continue
        name = gruppe.name if gruppe is not None else ""
        stoff = szene.gltf_materials[teil.material_index].get("name") or ""
        orte = np.round(np.asarray(world_positions(teil), dtype=float).reshape(-1, 3), 6)
        nummer = [nummern.setdefault(tuple(ort), len(nummern)) for ort in orte.tolist()]
        punkte.extend([None] * (len(nummern) - len(punkte)))
        for n, ort in zip(nummer, orte, strict=True):
            punkte[n] = ort
        rueckseiten = set(teil.back_triangles)
        for nr, dreieck in enumerate(np.asarray(teil.indices).reshape(-1, 3).tolist()):
            ecken = tuple(nummer[i] for i in dreieck)
            if nr in rueckseiten:
                hinten[frozenset(ecken)] = stoff
            else:
                vorn.append((ecken, stoff, name))
    if not vorn:
        raise ValueError(f"{pfad.name} enthält keine sichtbaren Flächen")

    stoffe = []
    for ecken, stoff, _ in vorn:
        rueck = hinten.get(frozenset(ecken), "")
        stoffe.append((stoff or rueck, rueck or stoff))
    return y_nach_z(np.array(punkte)), [list(e) for e, _, _ in vorn], stoffe, [n for *_, n in vorn]
