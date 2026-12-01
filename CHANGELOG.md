# Changelog

All notable changes to DLS GUI are listed here. Versions follow [Semantic Versioning](https://semver.org/):
`MAJOR.MINOR.PATCH` (PATCH: bug fixes, MINOR: new features, MAJOR: incompatible changes).

Write the changes of the next version under **[Unreleased]**: `python scripts/release.py X.Y.Z`
moves them under the new version, and they become the notes of the GitHub release
(and of the update dialog of the program).

## [Unreleased]

## [1.0.0] - 2026-12-01

### Added
- Automatic update from the GitHub releases: at start-up DLS GUI checks for a new version and can
  download and install it (Help → Check for Updates, can be turned off).
- Installers for Windows (setup.exe, no administrator rights needed), Debian/Ubuntu (.deb) and
  macOS (.dmg, Apple Silicon and Intel), built automatically by GitHub Actions.
- Help menu: user manual, check for updates, release page, version.

### Changed
- Multi-Angle analysis and L-curve reworked; Γ vs q² fit can be turned on or off,
  "Skip first points" field, invalid first correlator channels are skipped, robust beta.
- Data normalization according to the data type (g2, g2-1, g1²); ms added to the time units.
- Exports (FitData, FitParam, L-curve, Multi-Angle) with space separated columns.
- Plot toolbars (zoom, pan, save image); low tau, high tau and beta lines can be dragged in the Data plot.
- Export Fit / Export Fit Parameters: choice of the fit when the plots show more than one;
  repeated fits get a new color and a numbered label.

### Fixed
- Crashes with current numpy, scipy and matplotlib; several analysis bugs.
- x range of the size distribution plot.
- Windows build (cx_Freeze, Visual C++ runtime bundled); statsmodels dependency removed.
