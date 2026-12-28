import pytest

from compas.colors import Color
from compas.geometry import Box
from compas.geometry import Brep
from compas.geometry import Line
from compas.geometry import Point
from compas.geometry import Sphere
from compas_occt.brep import OCCBrep
from compas_occt.files import STEPItem
from compas_occt.files import read_brep
from compas_occt.files import read_iges
from compas_occt.files import read_step
from compas_occt.files import write_brep
from compas_occt.files import write_iges
from compas_occt.files import write_step
from compas_occt.files import write_step_items
from compas_occt.geometry import OCCNurbsCurve


def _geometries():
    return [OCCBrep.from_box(Box(1)), OCCBrep.from_sphere(Sphere(0.5))]


def test_iges_roundtrip_preserves_multiple_geometries(tmp_path):
    filepath = tmp_path / "multiple.iges"

    write_iges(filepath, _geometries())
    document = read_iges(filepath)

    assert len(document.geometries) == 2
    assert sorted(len(geometry.faces) for geometry in document.geometries) == [1, 6]

    compound = OCCBrep.from_iges(filepath, solid=False)
    assert len(compound.faces) == 7


def test_iges_roundtrip_preserves_all_faces(tmp_path):
    filepath = tmp_path / "multiple.iges"

    write_iges(filepath, _geometries())
    document = read_iges(filepath)

    assert sum(len(geometry.faces) for geometry in document.geometries) == 7


def test_iges_writer_validates_document_and_mode(tmp_path):
    with pytest.raises(ValueError):
        write_iges(tmp_path / "empty.iges", [])

    with pytest.raises(ValueError):
        write_iges(tmp_path / "invalid-mode.iges", [OCCBrep.from_box(Box(1))], mode=2)


def test_iges_writer_supports_brep_mode_and_units(tmp_path):
    filepath = tmp_path / "brep-mode.iges"

    write_iges(filepath, [OCCBrep.from_box(Box(1))], unit="M", mode=1)

    assert read_iges(filepath).geometries


def test_brep_file_roundtrip_preserves_multiple_geometries(tmp_path):
    filepath = tmp_path / "multiple.brep"

    write_brep(filepath, _geometries())
    document = read_brep(filepath)

    assert len(document.geometries) == 2
    assert all(geometry.is_solid for geometry in document.geometries)


def test_brep_writer_rejects_empty_documents(tmp_path):
    with pytest.raises(ValueError):
        write_brep(tmp_path / "empty.brep", [])


@pytest.mark.parametrize("reader", [read_brep, read_step, read_iges])
def test_readers_reject_missing_files(tmp_path, reader):
    with pytest.raises(ValueError):
        reader(tmp_path / "missing.file")


def test_step_roundtrip_preserves_multiple_geometries(tmp_path):
    filepath = tmp_path / "multiple.step"

    write_step(filepath, _geometries(), name="Multiple geometries")
    document = read_step(filepath)

    assert len(document.geometries) == 2
    assert sorted(len(geometry.faces) for geometry in document.geometries) == [1, 6]

    compound = OCCBrep.from_step(filepath)
    assert len(compound.faces) == sum(len(geometry.faces) for geometry in document.geometries)


def test_step_writer_writes_header_metadata(tmp_path):
    filepath = tmp_path / "header.step"

    write_step(filepath, _geometries(), author="COMPAS", name="Multiple geometries", description="STEP roundtrip", organization="compas.dev")

    text = filepath.read_text()
    assert "COMPAS" in text
    assert "compas.dev" in text
    assert "STEP roundtrip" in text
    assert len(read_step(filepath).geometries) == 2


def test_step_roundtrip_accepts_mixed_occ_geometries(tmp_path):
    filepath = tmp_path / "mixed.step"
    curve = OCCNurbsCurve.from_line(Line(Point(0, 0, 0), Point(1, 0, 0)))
    brep = OCCBrep.from_box(Box(1))

    write_step(filepath, [curve, brep])
    document = read_step(filepath)

    assert len(document.geometries) == 2
    assert sorted(len(geometry.faces) for geometry in document.geometries) == [0, 6]
    assert any(len(geometry.edges) == 1 for geometry in document.geometries)


def test_step_items_preserve_separate_roots_with_names_colors_and_layers(tmp_path):
    filepath = tmp_path / "parts.step"
    box = Brep.from_box(Box(1, 2, 3))

    write_step_items(
        filepath,
        [
            STEPItem(box, "First part", Color(0.1, 0.2, 0.3), "First layer"),
            STEPItem(box, "Second part", Color(0.4, 0.5, 0.6), "Second layer"),
        ],
    )

    document = read_step(filepath)
    assert [geometry.volume for geometry in document.geometries] == pytest.approx([6, 6])
    assert [name for _, name, _ in OCCBrep.from_step_with_attributes(filepath)] == ["First part", "Second part"]
    text = filepath.read_text()
    assert text.count("COLOUR_RGB(") == 2
    for layer in ("First layer", "Second layer"):
        assert "PRESENTATION_LAYER_ASSIGNMENT('{}'".format(layer) in text


def test_step_items_write_units_schema_and_header_without_affecting_later_files(tmp_path):
    first = tmp_path / "explicit.step"
    second = tmp_path / "defaults.step"
    items = [STEPItem(geometry) for geometry in _geometries()]

    write_step_items(first, items, unit="m", schema="AP242DIS", author="Test author", name="Test file", description="Test description", organization="Test organization")
    write_step_items(second, items)

    text = first.read_text()
    assert "AP242_MANAGED_MODEL_BASED_3D_ENGINEERING_MIM_LF" in text
    assert "FILE_NAME('Test file'" in text
    for header_value in ("Test author", "Test description", "Test organization"):
        assert header_value in text
    assert "SI_UNIT($,.METRE.)" in text
    assert len(read_step(first).geometries) == 2
    assert sorted(geometry.volume for geometry in read_step(first).geometries) == pytest.approx(sorted(item.geometry.volume for item in items))

    defaults = second.read_text()
    assert "AUTOMOTIVE_DESIGN" in defaults
    assert "SI_UNIT(.MILLI.,.METRE.)" in defaults
    assert "Test file" not in defaults


@pytest.mark.parametrize(
    ("options", "message"),
    [
        ({"unit": "invalid"}, "Unsupported STEP file unit"),
        ({"schema": "invalid"}, "Unsupported STEP schema"),
        ({"schema": "AP203"}, "cannot store surface colors or presentation layers"),
    ],
)
def test_step_items_reject_unsupported_options(tmp_path, options, message):
    filepath = tmp_path / "invalid.step"
    item = STEPItem(OCCBrep.from_box(Box(1)), color=Color.red())
    with pytest.raises(ValueError, match=message):
        write_step_items(filepath, [item], **options)
    assert not filepath.exists()


def test_step_items_reject_empty_inputs_and_failed_writes(tmp_path):
    with pytest.raises(ValueError, match="requires at least one item"):
        write_step_items(tmp_path / "empty.step", ())
    with pytest.raises(ValueError, match="could not be written"):
        write_step_items(tmp_path / "missing" / "output.step", [STEPItem(OCCBrep.from_box(Box(1)))])


def test_writers_reject_geometry_without_native_shape(tmp_path):
    with pytest.raises(TypeError):
        write_step(tmp_path / "invalid.step", [object()])
    with pytest.raises(TypeError):
        write_brep(tmp_path / "invalid.brep", [object()])
