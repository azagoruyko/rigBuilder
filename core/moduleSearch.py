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


def searchModules(query: str, k: int | None = None, *, paths=None, roots=None) -> list[tuple[str, float]]:
    """Rank the active workspace's modules by name, path, and documentation."""
    query = query.strip().replace("\\", "/")
    if not query or (k is not None and k <= 0):
        return []

    if paths is None:
        paths = tuple(UidManager.uids().values())

    if roots is None:
        roots = (settings.modulesPath, *settings.moduleDependenciesPaths)

    literal = query.casefold()
    normalized = _searchText(query)
    terms = set(normalized.split())
    results = []
    for path in paths:
        filename = os.path.basename(path)
        name = os.path.splitext(filename)[0]
        normalizedName = _searchText(name)
        location = path
        for root in roots:
            location = relativePath(path, root)
            if location != path:
                break

        location = location.replace("\\", "/")
        normalizedLocation = _searchText(os.path.splitext(location)[0])
        if literal in (name.casefold(), filename.casefold()) or (normalized and normalized == normalizedName):
            score = 1.0
        elif literal in name.casefold() or (normalized and normalized in normalizedName):
            score = 0.9
        elif literal in location.casefold() or (normalized and normalized in normalizedLocation):
            score = 0.75
        else:
            if not terms:
                continue

            doc = getModuleDoc(path)
            if doc is None or not terms.issubset(f"{normalizedLocation} {_searchText(doc)}".split()):
                continue

            score = 0.6

        results.append((path, score))

    results.sort(key=lambda item: (-item[1], os.path.basename(item[0]).casefold(), item[0].casefold()))
    return results[:k]
