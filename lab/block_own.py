"""block_own - the walk that finds every strategy signal written in a file of its own: each file
of a folder named block_own_, and every part of its tables, so many builders add parts at once and
none edits the shared list (RB-1033). It reads the shared pieces, never the list of parts."""

from __future__ import annotations

from collections.abc import Mapping
from importlib import import_module
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from types import ModuleType

from lab.block_base import Spot

HERE = Path(__file__).parent  #: the product's own folder, whose files are imported by name
PREFIX = "block_own_"  #: the start of the name of every file of parts of its own


def _load(path: Path) -> ModuleType:
    """The file's module: by its name in the product's own folder, so a row's freeze finds it."""
    if path.parent.resolve() == HERE.resolve():
        return import_module(f"{__package__}.{path.stem}")
    spec = spec_from_file_location(path.stem, path)
    if spec is None or spec.loader is None:
        raise ValueError(f"{path.name}: not a module that can be read")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _tables(module: ModuleType) -> dict[str, Spot]:
    """Every part of the module's tables: each mapping of its names whose values are all parts;
    two different parts under one name are refused by that name and the file."""
    found: dict[str, Spot] = {}
    for value in vars(module).values():
        if isinstance(value, Mapping) and all(isinstance(v, Spot) for v in value.values()):
            for name, spot in value.items():
                if found.setdefault(name, spot) != spot:
                    raise ValueError(f"{name}: given twice in {module.__name__}")
    return found


def own_parts(folder: Path = HERE) -> Mapping[str, Spot]:
    """Every part of every block_own_ file of the folder, by name; a name two files give is
    refused by that name, and a file with no part by its own."""
    parts: dict[str, Spot] = {}
    givers: dict[str, str] = {}
    for path in sorted(folder.glob(f"{PREFIX}*.py")):
        found = _tables(_load(path))
        if not found:
            raise ValueError(f"{path.stem}: a file of its own that gives no part")
        for name, spot in found.items():
            if name in parts:
                raise ValueError(f"{name}: given by both {givers[name]} and {path.stem}")
            parts[name], givers[name] = spot, path.stem
    return parts
