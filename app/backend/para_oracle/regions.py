"""Swiss regions a pilot may name, resolved to cantons and districts, in German, French, Italian and English.

Each launch knows its canton, district and municipality (data/site_regions.json, from swisstopo's
boundaries via scripts/build_site_regions.py), so a region filter is a lookup, not a guess.

- Cantons: names and abbreviations (Glarus, Glaris, Glarona, GL).
- The seven large regions of the Federal Statistical Office (BFS Grossregionen, NUTS 2), e.g.
  Ostschweiz = GL, SH, AR, AI, SG, GR, TG.
- Common flying regions by district (team assumption, 2026-11-05): Berner Oberland, Oberwallis,
  Unterwallis, Engadin, and Romandie as the French-speaking cantons including bilingual FR and VS.
"""

import re
import unicodedata
from dataclasses import dataclass

CANTONS: dict[str, tuple[str, ...]] = {
    # Code: names (the first is the label), in German, French, Italian and English.
    "ZH": ("Zürich", "Zurich", "Zurigo"),
    "BE": ("Bern", "Berne", "Berna"),
    "LU": ("Luzern", "Lucerne", "Lucerna"),
    "UR": ("Uri",),
    "SZ": ("Schwyz", "Schwytz", "Svitto"),
    "OW": ("Obwalden", "Obwald", "Obvaldo"),
    "NW": ("Nidwalden", "Nidwald", "Nidvaldo"),
    "GL": ("Glarus", "Glaris", "Glarona"),
    "ZG": ("Zug", "Zoug", "Zugo"),
    "FR": ("Freiburg", "Fribourg", "Friburgo"),
    "SO": ("Solothurn", "Soleure", "Soletta"),
    "BS": ("Basel-Stadt", "Bâle-Ville", "Basilea Città", "Basel City"),
    "BL": ("Basel-Landschaft", "Bâle-Campagne", "Basilea Campagna", "Baselland", "Basel-Land"),
    "SH": ("Schaffhausen", "Schaffhouse", "Sciaffusa"),
    "AR": ("Appenzell Ausserrhoden", "Appenzell Rhodes-Extérieures", "Appenzello Esterno"),
    "AI": ("Appenzell Innerrhoden", "Appenzell Rhodes-Intérieures", "Appenzello Interno"),
    "SG": ("St. Gallen", "Saint-Gall", "San Gallo", "Sankt Gallen", "St Gallen"),
    "GR": ("Graubünden", "Grisons", "Grigioni", "Grischun", "Bünden"),
    "AG": ("Aargau", "Argovie", "Argovia"),
    "TG": ("Thurgau", "Thurgovie", "Turgovia"),
    "TI": ("Tessin", "Ticino"),
    "VD": ("Waadt", "Vaud"),
    "VS": ("Wallis", "Valais", "Vallese"),
    "NE": ("Neuenburg", "Neuchâtel", "Neuchatel"),
    "GE": ("Genf", "Genève", "Ginevra", "Geneva"),
    "JU": ("Jura", "Giura"),
}


@dataclass(frozen=True)
class Region:
    label: str
    cantons: frozenset[str] = frozenset()
    """Every launch in these cantons."""
    districts: frozenset[tuple[str, str]] = frozenset()
    """And every launch in these (canton, district) pairs."""

    def contains(self, canton: str | None, district: str | None) -> bool:
        return canton in self.cantons or (canton, district) in self.districts


def _districts(canton: str, *names: str) -> frozenset[tuple[str, str]]:
    return frozenset((canton, name) for name in names)


# Names (any language) -> region. The first name is the label.
_NAMED: list[tuple[tuple[str, ...], Region]] = [
    # BFS Grossregionen.
    (
        ("Ostschweiz", "Eastern Switzerland", "East Switzerland", "Suisse orientale", "Svizzera orientale"),
        Region("Eastern Switzerland (GL, SH, AR, AI, SG, GR, TG)", frozenset({"GL", "SH", "AR", "AI", "SG", "GR", "TG"})),
    ),
    (
        ("Zentralschweiz", "Innerschweiz", "Central Switzerland", "Suisse centrale", "Svizzera centrale"),
        Region("Central Switzerland (LU, UR, SZ, OW, NW, ZG)", frozenset({"LU", "UR", "SZ", "OW", "NW", "ZG"})),
    ),
    (
        ("Nordwestschweiz", "Northwestern Switzerland", "Northwest Switzerland", "Suisse du Nord-Ouest", "Svizzera nordoccidentale"),
        Region("Northwestern Switzerland (BS, BL, AG)", frozenset({"BS", "BL", "AG"})),
    ),
    (
        ("Espace Mittelland",),  # not "Mittelland": that is the Plateau, without the Oberland
        Region("Espace Mittelland (BE, FR, SO, NE, JU)", frozenset({"BE", "FR", "SO", "NE", "JU"})),
    ),
    (
        ("Genferseeregion", "Région lémanique", "Lake Geneva region", "Regione del Lemano", "Arc lémanique"),
        Region("Lake Geneva region (VD, VS, GE)", frozenset({"VD", "VS", "GE"})),
    ),
    # Common flying regions (team assumption).
    (
        ("Westschweiz", "Romandie", "Suisse romande", "Western Switzerland", "Svizzera romanda"),
        Region("Western Switzerland (GE, VD, NE, JU, FR, VS)", frozenset({"GE", "VD", "NE", "JU", "FR", "VS"})),
    ),
    (
        ("Berner Oberland", "Bernese Oberland", "Oberland bernois", "Oberland bernese"),
        Region(
            "Bernese Oberland (districts Interlaken-Oberhasli, Frutigen-Niedersimmental, Obersimmental-Saanen, Thun)",
            districts=_districts("BE", "Interlaken-Oberhasli", "Frutigen-Niedersimmental", "Obersimmental-Saanen", "Thun"),
        ),
    ),
    (
        ("Oberwallis", "Upper Valais", "Haut-Valais", "Alto Vallese"),
        Region(
            "Upper Valais (districts Brig, Goms, Leuk, Raron, Visp)",
            districts=_districts("VS", "Brig", "Goms", "Leuk", "Raron", "Östlich Raron", "Westlich Raron", "Visp"),
        ),
    ),
    (
        ("Unterwallis", "Lower Valais", "Bas-Valais", "Valais romand", "Basso Vallese"),
        Region(
            "Lower Valais (districts Conthey, Entremont, Hérens, Martigny, Monthey, Saint-Maurice, Sierre, Sion)",
            districts=_districts(
                "VS", "Conthey", "Entremont", "Hérens", "Martigny", "Monthey", "Saint-Maurice", "Sierre", "Sion"
            ),
        ),
    ),
    (
        ("Engadin", "Engadine", "Engiadina", "Engadina"),
        Region("Engadine (regions Maloja, Engiadina Bassa/Val Müstair)", districts=_districts("GR", "Maloja", "Engiadina Bassa/Val Müstair")),
    ),
]

_FILLER = re.compile(
    r"\b(kanton|canton|cantone|region|regione|the|im|in|der|die|das|le|la|les|del|della|di|du|de|of|switzerland|schweiz|suisse|svizzera)\b"
)
_ALSO_SWITZERLAND = {"eastern", "central", "western", "northwestern", "northwest", "east"}


def _key(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def _short_key(text: str) -> str:
    """The key without filler words: "Kanton Glarus" and "canton of Glarus" become "glarus"."""
    return " ".join(_FILLER.sub(" ", _key(text)).split())


def _index() -> dict[str, Region]:
    index: dict[str, Region] = {}
    for code, names in CANTONS.items():
        region = Region(f"canton {names[0]} ({code})", frozenset({code}))
        for name in (code, *names):
            index[_key(name)] = region
            index[_short_key(name)] = region
    for names, region in _NAMED:
        for name in names:
            index[_key(name)] = region
            if _short_key(name) not in _ALSO_SWITZERLAND:  # "eastern" alone is too vague
                index.setdefault(_short_key(name), region)
    return index


_INDEX = _index()
_SPLIT = re.compile(r"\s*(?:,|;|\+|/|\band\b|\bund\b|\bet\b|\be\b|\bor\b|\boder\b|\bou\b|\bo\b)\s*", re.IGNORECASE)


def resolve_region(text: str) -> Region:
    """The region a pilot named, or several joined by "and" or commas. ValueError if unknown."""
    text = text.strip()
    whole = _INDEX.get(_key(text)) or _INDEX.get(_short_key(text))
    if whole:
        return whole
    parts = [p for p in _SPLIT.split(text) if p.strip()]
    regions = []
    for part in parts:
        region = _INDEX.get(_key(part)) or _INDEX.get(_short_key(part))
        if region is None:
            raise ValueError(
                f"unknown region {part!r}; use a canton (e.g. Glarus, GL), a large region (Eastern Switzerland, "
                f"Central Switzerland, Western Switzerland, Northwestern Switzerland, Espace Mittelland, Lake Geneva "
                f"region) or one of Bernese Oberland, Upper Valais, Lower Valais, Engadine"
            )
        regions.append(region)
    if len(regions) == 1:
        return regions[0]
    return Region(
        " + ".join(r.label for r in regions),
        frozenset().union(*(r.cantons for r in regions)),
        frozenset().union(*(r.districts for r in regions)),
    )
