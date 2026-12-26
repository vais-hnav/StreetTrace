"""Load one read-only Turtle snapshot independently of the web interface."""

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from stat import S_ISREG

import rdflib
from rdflib import Graph, RDF, SDO, URIRef

# Keep lexical forms (including leading zeros) when loading and verifying exports.
rdflib.NORMALIZE_LITERALS = False

DEFAULT_DATA = Path(__file__).resolve().parents[1] / "motores_niedersachsen_gastro.ttl"
REFERENCE_SHA256 = "0eb8c75ff065e7f8c002e2f8bf6db899b4681fb53c3d47212761828f3acd780c"
STREET = URIRef("https://motores.ai/ontology/Street")


class DatasetError(Exception):
    """A problem with the selected file that an editor can act on."""


@dataclass(frozen=True)
class Dataset:
    path: Path
    sha256: str
    size_bytes: int
    graph: Graph
    venue_count: int
    street_count: int

    @property
    def triple_count(self) -> int:
        return len(self.graph)

    @property
    def is_reference(self) -> bool:
        return self.sha256 == REFERENCE_SHA256


def load_dataset(path: Path = DEFAULT_DATA) -> Dataset:
    try:
        path = path.expanduser().resolve()
        if not S_ISREG(path.stat().st_mode):
            raise DatasetError("Choose a regular Turtle file (.ttl) instead of a folder or device.")
        data = path.read_bytes()
    except FileNotFoundError as exc:
        raise DatasetError("File not found. Check the filename and folder.") from exc
    except (OSError, RuntimeError) as exc:
        raise DatasetError("Cannot read this file. Check its path and read permissions.") from exc

    # Hash and parse the very same bytes, even if the file is replaced during loading.
    digest = sha256(data).hexdigest()
    graph = Graph()
    try:
        graph.parse(data=data, format="turtle", publicID=path.as_uri())
    except UnicodeDecodeError as exc:
        raise DatasetError("The file must be saved as UTF-8 encoded Turtle.") from exc
    except Exception as exc:
        # RDFLib's Turtle parser can also raise built-in exceptions on malformed input.
        # Never publish a partial graph, raw input excerpts or local paths.
        raise DatasetError("Invalid Turtle. Check the file syntax and try again.") from exc

    return Dataset(
        path=path,
        sha256=digest,
        size_bytes=len(data),
        graph=graph,
        venue_count=len(set(graph.subjects(RDF.type, SDO.FoodEstablishment))),
        street_count=len(set(graph.subjects(RDF.type, STREET))),
    )
