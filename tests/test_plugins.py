from importlib.metadata import distribution
from math import pi
import sys

import pytest
from compas.geometry import Arc
from compas.geometry import Brep
from compas.geometry import Circle
from compas.geometry import Cone
from compas.geometry import Cylinder
from compas.geometry import Ellipse
from compas.geometry import Frame
from compas.geometry import LineCurve
from compas.geometry import NurbsCurve
from compas.geometry import NurbsSurface
from compas.geometry import Sphere
from compas.geometry import Torus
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
    entry_points = distribution("compas_occt").entry_points
    assert {entry.value for entry in entry_points.select(group="compas.plugins")} == {
        "compas_occt.plugins.brep",
        "compas_occt.plugins.curves",
        "compas_occt.plugins.intersections",
        "compas_occt.plugins.surfaces",
    }
    manager = PluginManager(entry_points_provider=entry_points.select)
    occ_modules = {name for name in sys.modules if name == "OCC" or name.startswith("OCC.")}

    assert manager.load_plugins() == 140
    assert {plugin.priority for plugins in manager.registry.values() for plugin in plugins} == {10}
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


def test_core_cone_factory_uses_the_frame_origin_as_the_base():
    frame = Frame([2, 3, 4], [0, 1, 0], [0, 0, 1])
    cone = Cone(radius=2, height=3, frame=frame)

    brep = Brep.from_cone(cone)

    assert type(brep) is Brep
    assert brep.is_valid and brep.is_solid
    assert brep.volume == pytest.approx(cone.volume)
    assert list(brep.centroid) == pytest.approx(list(frame.point + frame.zaxis * (cone.height / 4)))


def test_core_from_curves_builds_planar_faces_for_closed_boundaries():
    ellipse = Ellipse(3, 2, frame=Frame([0, 0, 2], [1, 0, 0], [0, 1, 0]))
    brep = Brep.from_curves([Circle(2), ellipse])

    assert brep.is_valid and brep.is_compound
    assert len(brep.faces) == 2
    assert brep.area == pytest.approx(10 * pi)
    with pytest.raises(ValueError, match="closed planar"):
        Brep.from_curves([LineCurve([0, 0, 0], [1, 0, 0])])


@pytest.mark.parametrize("path", [LineCurve([1, 2, 3], [5, 2, 3]), Arc(4, pi / 2, 0)])
def test_core_pipe_factory_sweeps_the_path_with_optional_caps(path):
    radius = 0.5
    open_pipe = Brep.from_pipe(path, radius)
    solid_pipe = Brep.from_pipe(path, radius, cap_ends=True)

    assert open_pipe.is_valid and open_pipe.is_shell
    assert solid_pipe.is_valid and solid_pipe.is_solid
    assert solid_pipe.volume == pytest.approx(pi * radius**2 * path.length, rel=0.005)


@pytest.mark.parametrize("start, end", [(0.5, 4.5), (4.5, 0.5), (0.0, 2 * pi), (0.0, 1e-10)])
def test_core_arc_factory_preserves_radius_length_and_direction(start, end):
    arc = Arc(2, start, end, frame=Frame([2, 3, 4], [0, 1, 0], [0, 0, 1]))

    curve = NurbsCurve.from_arc(arc)
    u, v = curve.domain

    assert type(curve) is NurbsCurve
    assert curve.point_at(u).distance_to_point(arc.point_at(0)) < 1e-12
    assert curve.point_at(v).distance_to_point(arc.point_at(1)) < 1e-12
    assert curve.point_at((u + v) / 2).distance_to_point(arc.center) == pytest.approx(arc.radius)
    assert curve.length == pytest.approx(arc.length, abs=1e-12)


@pytest.mark.parametrize(
    "shape_type, params, factory, offset, periodic_v",
    [
        (Cylinder, (2, 4), NurbsSurface.from_cylinder, 2, False),
        (Sphere, (2,), NurbsSurface.from_sphere, 2, False),
        (Torus, (3, 1), NurbsSurface.from_torus, 4, True),
    ],
)
def test_core_analytic_surface_factories_preserve_placement(shape_type, params, factory, offset, periodic_v):
    frame = Frame([2, 3, 4], [0, 1, 0], [0, 0, 1])
    surface = factory(shape_type(*params, frame=frame))

    assert type(surface) is NurbsSurface
    assert list(surface.point_at(0, 0)) == pytest.approx(list(frame.point + frame.xaxis * offset))
    assert surface.is_periodic_u
    assert surface.is_periodic_v == periodic_v
    face = surface.to_brep()
    assert face.is_valid and face.is_surface
    if shape_type is Cylinder:
        lower, upper = surface.domain_v
        assert (lower, upper) == pytest.approx((-2, 2))
        assert surface.point_at(0, lower).distance_to_point(surface.point_at(0, upper)) == pytest.approx(4)
