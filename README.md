# compas_occt

Fast [OpenCASCADE (OCCT 8)](https://github.com/Open-Cascade-SAS/OCCT) geometry for COMPAS —
NURBS curves and surfaces, Breps, booleans, and STEP/IGES/STL/BREP I/O.

It provides an alternative backend for applications that use `compas.geometry` with
[`compas_occ`](https://github.com/compas-dev/compas_occ). One compiled
[`nanobind`](https://github.com/wjakob/nanobind) module links OCCT directly, so installation
requires no `pythonocc-core`.

Built for **COMPAS 3** (`compas>=3,<4`) and **Python 3.12+**. Wheels are published for Linux,
macOS (Intel and Apple Silicon) and Windows.

## Install

```bash
pip install compas_occt
```

`compas_occt` registers its Brep, curve, surface and intersection plugins through the
`compas.plugins` entry-point group. Use one OCC backend per environment so COMPAS dispatches
geometry operations consistently.

## Compatibility with compas_occ

- Applications using core factories, such as `Brep.from_box` and `NurbsCurve.from_points`,
  can switch backends through their environment dependencies.
- Code importing `compas_occ` or using `OCC.Core` handles requires migration. The native
  handles exposed by `compas_occt` are nanobind objects. Use shared COMPAS geometry JSON or
  STEP to exchange supported geometry between backends. JSON containing concrete
  `compas_occ` class names still resolves those classes from the original package.
- Some COMPAS 3 hooks remain unimplemented by both backends. These include Brep containment,
  contours, planar hole capping, removal of unused topology and NURBS curve OBJ export.

## Usage

```python
from compas.geometry import Box, Brep, NurbsCurve, Point

# COMPAS dispatches to the OCCT backend
brep = Brep.from_box(Box(1))
print(brep.volume)
brep.to_step("box.step")

curve = NurbsCurve.from_points([Point(0, 0, 0), Point(3, 6, 0), Point(6, -3, 3), Point(10, 0, 0)])
print(curve.length)

# the backend classes are available directly, too
from compas_occt.brep import OCCBrep

occbrep = OCCBrep.from_box(Box(1))
tessellation = occbrep.to_tessellation(linear_deflection=0.01, angular_deflection=10)
```

To show an `OCCBrep` in `compas_viewer`, add it as a core Brep: `Brep.from_native(occbrep.native_brep)`.

## Documentation

<https://petrasvestartas.github.io/compas_occt/>

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) and the docs for building from source with `uv sync --group dev`. Report bugs on the
[issue tracker](https://github.com/petrasvestartas/compas_occt/issues).

## License

MIT
