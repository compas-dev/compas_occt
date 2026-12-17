from importlib.metadata import EntryPoint
import sys

import pytest
from compas.geometry import Brep
from compas.plugins import ExtensionPoint
from compas.plugins import PluginManager


INTERSECTION_PLUGIN_NAMES = [
    "intersection_line_surface",
    "intersection_plane_surface",
    "intersection_curve_surface",
    "intersection_surface_surface",
    "intersection_line_brep",
    "intersection_plane_brep",
    "intersection_curve_brep",
    "intersection_surface_brep",
]


def test_entry_point_exposes_factory_plugins():
    entry_points = [
        EntryPoint(name="compas_occ_brep", value="compas_occt.plugins.brep", group="compas.plugins"),
        EntryPoint(name="compas_occ_curves", value="compas_occt.plugins.curves", group="compas.plugins"),
        EntryPoint(name="compas_occ_intersections", value="compas_occt.plugins.intersections", group="compas.plugins"),
        EntryPoint(name="compas_occ_surfaces", value="compas_occt.plugins.surfaces", group="compas.plugins"),
    ]
    manager = PluginManager(entry_points_provider=lambda *, group: entry_points)
    occ_modules = {name for name in sys.modules if name == "OCC" or name.startswith("OCC.")}

    assert manager.load_plugins() == 133
    assert {name for name in sys.modules if name == "OCC" or name.startswith("OCC.")} == occ_modules
    assert ExtensionPoint("https://plugins.compas.dev/", "brep-factories", "from_box") in manager.registry
    assert ExtensionPoint("https://plugins.compas.dev/", "brep-operations", "from_boolean_union") in manager.registry
    assert ExtensionPoint("https://plugins.compas.dev/", "nurbscurve-factories", "from_points") in manager.registry
    assert ExtensionPoint("https://plugins.compas.dev/", "nurbssurface-factories", "from_points") in manager.registry
    assert ExtensionPoint("https://plugins.compas.dev/", "nurbssurface-queries", "surface_points") in manager.registry
    assert ExtensionPoint("https://plugins.compas.dev/", "brep-queries", "brep_area") in manager.registry
    assert ExtensionPoint("https://plugins.compas.dev/", "brep-queries", "brep_aabb") in manager.registry
    assert ExtensionPoint("https://plugins.compas.dev/", "brep-queries", "brep_obb") in manager.registry
    assert ExtensionPoint("https://plugins.compas.dev/", "brep-operations", "brep_to_tessellation") in manager.registry
    assert ExtensionPoint("https://plugins.compas.dev/", "brep-operations", "brep_tessellate") not in manager.registry
    assert ExtensionPoint("https://plugins.compas.dev/", "brep-operations", "brep_polygonize") not in manager.registry
    assert ExtensionPoint("https://plugins.compas.dev/", "brep-operations", "brep_copy") in manager.registry
    assert ExtensionPoint("https://plugins.compas.dev/", "brep-operations", "brep_transform") in manager.registry
    assert ExtensionPoint("https://plugins.compas.dev/", "brep-io", "brep_to_step") in manager.registry
    assert ExtensionPoint("https://plugins.compas.dev/", "brep-interchange", "occ.read") in manager.registry
    assert ExtensionPoint("https://plugins.compas.dev/", "brep-interchange", "occ.write") in manager.registry
    assert ExtensionPoint("https://plugins.compas.dev/", "brep-interchange", "writer_backend") in manager.registry
    assert not any(extension.category == "brep-serialization" for extension in manager.registry)
    assert ExtensionPoint("https://plugins.compas.dev/", "intersections", "intersection_surface_brep") in manager.registry


@pytest.mark.parametrize("name", INTERSECTION_PLUGIN_NAMES)
def test_intersection_plugin_signature_matches_core_pluggable(name, assert_plugin_signature):
    from compas.geometry import intersections as core_intersections
    from compas_occt.plugins import intersections as occ_intersections

    assert_plugin_signature(getattr(occ_intersections, name), getattr(core_intersections, name))


def test_brep_plugins_use_stable_wrapper():
    from compas.geometry import Box
    from compas.geometry import Brep
    from compas.geometry import Tessellation
    from compas.geometry import brep_json_context

    brep = Brep.from_box(Box(1))
    brep.units = "mm"

    assert type(brep) is Brep
    assert brep.is_valid
    assert brep.is_solid
    assert len(brep.vertices) == 8
    assert len(brep.edges) == 12
    assert len(brep.loops) == 6
    assert len(brep.faces) == 6
    assert brep.area == 6.0
    assert brep.volume == pytest.approx(1.0)

    tessellation = brep.to_tessellation(linear_deflection=0.01, angular_deflection=12.0)

    assert isinstance(tessellation, Tessellation)
    assert not hasattr(brep, "tessellate")
    assert not hasattr(brep, "polygonize")
    assert not hasattr(brep, "to_polygonal_surface")

    with brep_json_context(backend="occ"):
        restored = Brep.from_jsonstring(brep.to_jsonstring())
    assert type(restored) is Brep
    assert restored.is_valid
    assert restored.volume == pytest.approx(brep.volume)


def test_brep_copy_and_transform_plugins():
    from compas.geometry import Box
    from compas.geometry import Brep
    from compas.geometry import Translation

    brep = Brep.from_box(Box(1))
    copied = brep.copy()

    assert type(copied) is Brep
    assert copied.native_brep is not brep.native_brep
    assert copied.volume == pytest.approx(brep.volume)
    assert copied.aabb.xsize == pytest.approx(1.0)
    assert copied.obb.xsize == pytest.approx(1.0)

    copied.transform(Translation.from_vector([1.0, 2.0, 3.0]))

    assert copied.centroid == [1.0, 2.0, 3.0]
    assert brep.centroid == [0.0, 0.0, 0.0]


requires_core_operations = pytest.mark.skipif(
    not hasattr(Brep, "distance_to_brep"),
    reason="Brep.from_polygon and Brep.distance_to_brep need a later COMPAS release",
)


@requires_core_operations
@pytest.mark.parametrize("reverse_hole", [False, True])
def test_brep_from_polygon_with_holes(reverse_hole):
    from compas.geometry import Brep
    from compas.geometry import Polygon

    hole = [[1, 1, 0], [2, 1, 0], [2, 2, 0], [1, 2, 0]]
    if reverse_hole:
        hole.reverse()
    brep = Brep.from_polygon(Polygon([[0, 0, 0], [4, 0, 0], [4, 4, 0], [0, 4, 0]]), [Polygon(hole)])

    assert type(brep) is Brep
    assert brep.is_valid
    assert len(brep.faces) == 1
    assert len(brep.loops) == 2
    assert brep.area == pytest.approx(15.0)


@requires_core_operations
def test_brep_from_polygon_without_holes():
    from compas.geometry import Brep
    from compas.geometry import Polygon

    brep = Brep.from_polygon(Polygon([[0, 0, 0], [1, 0, 0], [0, 1, 0]]))

    assert brep.is_valid
    assert brep.area == pytest.approx(0.5)


@requires_core_operations
@pytest.mark.parametrize(
    ("offset", "size", "expected"),
    [
        ([3, 0, 0], 1, 2.0),  # apart
        ([1, 0, 0], 1, 0.0),  # touching faces
        ([0.5, 0, 0], 1, 0.0),  # intersecting
        ([0, 0, 0], 0.5, 0.0),  # inside the other solid
    ],
)
def test_brep_distance_to_brep(offset, size, expected):
    from compas.geometry import Box
    from compas.geometry import Brep
    from compas.geometry import Frame

    a = Brep.from_box(Box(1))
    b = Brep.from_box(Box(size, frame=Frame(offset)))

    assert a.distance_to_brep(b) == pytest.approx(expected, abs=1e-9)
    assert b.distance_to_brep(a) == pytest.approx(expected, abs=1e-9)
