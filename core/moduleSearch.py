from __future__ import annotations

import os
import re
import xml.etree.ElementTree as ET
from functools import lru_cache

from .logger import logger
from .settings import settings
from .uidManager import UidManager
from .utils import relativePath


@lru_cache(maxsize=2048)
def _readModuleDoc(path: str, mtime: int, size: int) -> str | None:
    """Read module documentation and cache it by file version."""
    try:
        return ET.parse(path).getroot().findtext("doc", "")
    except (OSError, ET.ParseError, LookupError, ValueError):
        logger.exception(f"Failed to read module documentation: {path}")
        return None


def getModuleDoc(path: str) -> str | None:
    """Return the documentation or None if the module could not be read."""
    try:
        stat = os.stat(path)
    except OSError:
        return None

    return _readModuleDoc(path, stat.st_mtime_ns, stat.st_size)


def _searchText(text: str) -> str:
    """Normalize words, including identifiers such as CurveSkinLayers and IKSolver."""
    text = re.sub(r"([A-Z])([A-Z][a-z])", r"\1 \2", text)
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text)
    return " ".join(re.findall(r"[^\W_]+", text.casefold()))


def searchModules(
    query: str, k: int | None = None, *, paths=None, roots=None, namesOnly: bool = False
) -> list[str]:
    """Find modules case-insensitively and return paths in name order."""
    query = query.strip().replace("\\", "/").casefold()
    if not query or (k is not None and k <= 0):
        return []

    if paths is None:
        paths = tuple(UidManager.uids().values())

    if roots is None:
        roots = (settings.modulesPath, *settings.moduleDependenciesPaths)

    normalized = _searchText(query)
    terms = set(normalized.split())
    results = []
    for path in paths:
        filename = os.path.basename(path)
        name = os.path.splitext(filename)[0]
        normalizedName = _searchText(name)
        if query == filename.casefold() or query in name.casefold() or (normalized and normalized in normalizedName):
            results.append(path)
            continue
        if namesOnly:
            continue

        location = path
        for root in roots:
            location = relativePath(path, root)
            if location != path:
                break

        location = location.replace("\\", "/")
        normalizedLocation = _searchText(os.path.splitext(location)[0])
        if query in location.casefold() or (normalized and normalized in normalizedLocation):
            results.append(path)
            continue
        if not terms:
            continue

        doc = getModuleDoc(path)
        if doc is not None and terms.issubset(f"{normalizedLocation} {_searchText(doc)}".split()):
            results.append(path)

    results.sort(key=lambda path: (os.path.basename(path).casefold(), path.casefold()))
    return results[:k]
