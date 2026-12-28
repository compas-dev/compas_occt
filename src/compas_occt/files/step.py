"""STEP file reading and writing through Open CASCADE."""

from dataclasses import dataclass
from typing import Iterable
from typing import Optional

from compas.colors import Color
from compas_occt import _occt

from ._geometry import FileGeometry
from ._geometry import FilePath
from ._geometry import read_native
from ._geometry import shape_from_geometry


@dataclass
class STEPDocument:
    """Collection of geometries stored as separate STEP roots.

    Parameters
    ----------
    geometries
        The geometries in the document.

    """

    geometries: list[FileGeometry]


@dataclass(frozen=True)
class STEPItem:
    """Geometry and optional presentation metadata for one STEP root.

    Parameters
    ----------
    geometry
        The geometry backed by a native OCCT shape.
    name
        The product name of this root.
    color
        The surface color. STEP uses the RGB channels.
    layer
        The presentation layer of this root.

    """

    geometry: FileGeometry
    name: Optional[str] = None
    color: Optional[Color] = None
    layer: Optional[str] = None


class STEPReader:
    """Read all root geometries from a STEP file."""

    def __init__(self, source: FilePath) -> None:
        self.source = source

    def read(self) -> STEPDocument:
        """Read the STEP document.

        Returns
        -------
        STEPDocument
            The geometries stored as separate STEP roots.

        Raises
        ------
        ValueError
            If the file cannot be read.

        """
        from compas_occt.brep import OCCBrep

        shapes = read_native(_occt.read_step_roots, self.source, "STEP")
        return STEPDocument([OCCBrep.from_native(shape) for shape in shapes])


class STEPWriter:
    """Write geometries as separate roots of a STEP file."""

    def __init__(self, target: FilePath) -> None:
        self.target = target

    def write(
        self,
        document: STEPDocument,
        unit: str = "MM",
        author: Optional[str] = None,
        name: Optional[str] = None,
        description: Optional[str] = None,
        organization: Optional[str] = None,
    ) -> None:
        """Write a STEP document.

        Parameters
        ----------
        document
            The document to write.
        unit
            Base unit for the geometry.
        author
            File author.
        name
            Product name.
        description
            File description.
        organization
            Author organization.

        Raises
        ------
        ValueError
            If the document is empty or the file cannot be written.

        """
        if not document.geometries:
            raise ValueError("A STEP document requires at least one geometry.")
        shapes = [shape_from_geometry(geometry, "STEP") for geometry in document.geometries]
        try:
            _occt.write_step_shapes(shapes, str(self.target), unit, name or "", author or "", organization or "", description or "")
        except RuntimeError as error:
            raise ValueError("The STEP file could not be written: {}".format(self.target)) from error


def read_step(source: FilePath) -> STEPDocument:
    """Read all geometries from a STEP file."""
    return STEPReader(source).read()


def write_step(
    target: FilePath,
    geometries: Iterable[FileGeometry],
    unit: str = "MM",
    author: Optional[str] = None,
    name: Optional[str] = None,
    description: Optional[str] = None,
    organization: Optional[str] = None,
) -> None:
    """Write multiple geometries to a STEP file."""
    document = STEPDocument(list(geometries))
    STEPWriter(target).write(document, unit, author, name, description, organization)


def write_step_items(
    target: FilePath,
    items: Iterable[STEPItem],
    *,
    unit: str = "MM",
    schema: str = "AP214IS",
    author: Optional[str] = None,
    name: Optional[str] = None,
    description: Optional[str] = None,
    organization: Optional[str] = None,
) -> None:
    """Write STEP roots with individual names, surface colors, and layers.

    Parameters
    ----------
    target
        The output STEP file.
    items
        The geometries and presentation metadata to write in one file.
    unit
        STEP file unit. Coordinates of the input geometries are in millimetres.
        Supported values are `MM`, `CM`, `M`, `KM`, `UM`, `INCH`, `FT`, `MI`, `MIL`, and `UIN`.
    schema
        STEP schema. Supports `AP214CD`, `AP214DIS`, `AP214IS`, `AP242DIS`,
        and `AP203`. The latter requires roots without colors or layers.
    author
        The file author.
    name
        The file name stored in the STEP header.
    description
        The file description.
    organization
        The file author's organization.

    Raises
    ------
    TypeError
        If an item has no native OCCT shape.
    ValueError
        If the input is empty, the unit or schema is unsupported, the schema
        cannot represent the requested metadata, or the file cannot be written.

    """
    records = [(shape_from_geometry(item.geometry, "STEP"), item.name or "", item.color.rgb if item.color is not None else None, item.layer or "") for item in items]
    if not records:
        raise ValueError("A STEP file requires at least one item.")
    try:
        _occt.write_step_items(records, str(target), unit.upper(), schema.upper(), author or "", name or "", description or "", organization or "")
    except RuntimeError as error:
        raise ValueError("The STEP file could not be written: {}".format(target)) from error
