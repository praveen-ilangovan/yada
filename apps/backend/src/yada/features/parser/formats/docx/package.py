"""Safe, read-only access to DOCX packages (OPC parts inside a ZIP archive).

The package is untrusted input. This module is responsible only for safe
package access and XML integrity; it knows nothing about paragraphs, styles or
headings.

Guarantees
----------
- Nothing is extracted to disk, and no ZIP member is ever read without a bound:
  every read is chunked and counted against limits on the bytes *actually*
  decompressed, never against sizes declared in the archive.
- The archive is rejected if it has too many entries, unsafe or duplicate entry
  names (duplicates compared case-insensitively, as OPC part names are),
  encrypted entries, or compression other than stored/deflate.
- The main document part is found through ``_rels/.rels`` and the styles part
  through the main part's relationships. Targets are resolved relative to the
  source part, normalised, and rejected if they escape the package root, are
  external, or are ambiguous.
- Every XML part read is parsed with Expat and rejected if it is malformed or
  contains a DOCTYPE, an entity declaration or an external entity reference.
  Errors name the part, line and column.
- The main document part's effective content type (its ``Override`` in
  ``[Content_Types].xml``, else the ``Default`` for its extension) must be the
  DOCX Transitional main-document type. Macro-enabled documents, templates and
  other types are rejected.
- Strict OOXML packages are rejected explicitly, not misread.

Known limitations
-----------------
- ``zipfile`` reads the whole central directory when the archive is opened, so
  the entry-count limit is checked after that parse (its size is bounded by
  the file size).
- Relationship targets are percent-decoded and matched to entry names
  case-insensitively; other OPC part-name rules are not enforced.
- Content types are interpreted only for the main document part; other parts'
  declared types are not checked.
"""

import posixpath
import re
import zipfile
import zlib
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType, TracebackType
from typing import NamedTuple, Self
from urllib.parse import unquote, urlsplit
from xml.parsers import expat

from yada.features.parser.errors import BufferLimitError, SourceStructureError

_MiB = 1024 * 1024

_RELATIONSHIPS_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
_RELATIONSHIP = f"{{{_RELATIONSHIPS_NS}}}Relationship"
_OFFICE_DOCUMENT = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument"
_STYLES = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles"
_STRICT_RELATIONSHIP_PREFIX = "http://purl.oclc.org/ooxml/officeDocument/relationships/"
_CONTENT_TYPES = "[Content_Types].xml"
_CONTENT_TYPES_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
_DOCX_MAIN = "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"
_ROOT_RELATIONSHIPS = "_rels/.rels"
_SUPPORTED_COMPRESSION = {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED}
_DRIVE_LETTER = re.compile(r"^[A-Za-z]:")


@dataclass(frozen=True, slots=True)
class PackageLimits:
    """Limits on untrusted packages. Byte limits count actually decompressed bytes.

    Defaults are generous for real documents but stop hostile ones early:

    - ``max_entries``: typical DOCX files have tens of parts; image-heavy ones
      have hundreds to a few thousand.
    - ``max_small_part_bytes``: relationship, content-type and styles parts are
      usually kilobytes, rarely more than a few megabytes.
    - ``max_part_bytes``: ``document.xml`` for a very long book is tens of
      megabytes (300,000 paragraphs measured 40 MiB in research).
    - ``max_total_bytes``: a **reader-lifetime decompression budget**. Every
      decompressed byte counts, including repeated reads of the same part, so a
      two-pass parser consumes about twice the main part's size plus the other
      parts it reads; the default exceeds twice ``max_part_bytes`` for that
      reason. ``max_part_bytes`` applies independently to each read of a part.
      These limits bound decompression work and memory exposure; they are not a
      statement about the archive's total unique uncompressed size.
    - ``chunk_bytes``: the unit of every bounded read.
    """

    max_entries: int = 10_000
    max_small_part_bytes: int = 16 * _MiB
    max_part_bytes: int = 256 * _MiB
    max_total_bytes: int = 1024 * _MiB
    chunk_bytes: int = 64 * 1024

    def __post_init__(self) -> None:
        for name in ("max_entries", "max_small_part_bytes", "max_part_bytes", "max_total_bytes", "chunk_bytes"):
            value = getattr(self, name)
            if type(value) is not int or value < 1:
                raise ValueError(f"{name} must be a positive int, got {value!r}")
        if not self.max_small_part_bytes <= self.max_part_bytes <= self.max_total_bytes:
            raise ValueError("limits must satisfy max_small_part_bytes <= max_part_bytes <= max_total_bytes")


class XmlEvent(NamedTuple):
    """One XML parse event. Names use Clark notation: ``{namespace}local``.

    ``start_namespace`` (``name`` = prefix, ``""`` for the default namespace;
    ``text`` = URI) arrives before the start of the element declaring it, and
    ``end_namespace`` (``name`` = prefix) after that element ends. They let
    consumers resolve prefixes that appear in attribute *values*, such as
    ``mc:Choice/@Requires``.
    """

    kind: str  # "start", "end", "text", "start_namespace" or "end_namespace"
    name: str = ""
    attributes: Mapping[str, str] = MappingProxyType({})  # immutable: shared by all non-start events
    text: str = ""


class _Relationship(NamedTuple):
    id: str
    type: str
    target: str
    external: bool


class _UnsafeXml(Exception):
    pass


class DocxPackageReader:
    """Validated access to the parts of one DOCX package. Use as a context manager.

    Opening the package validates the archive, ``[Content_Types].xml`` and the
    relationships, and resolves ``document_part`` (always present) and
    ``styles_part`` (``None`` only when no styles relationship exists). Part
    names are the archive's own entry names, without a leading slash.

    Filesystem errors (``FileNotFoundError``, ``PermissionError``, ...) propagate
    unchanged. Invalid or unsafe structure raises ``SourceStructureError``;
    exceeding a byte limit raises ``BufferLimitError``.
    """

    def __init__(self, path: str | Path, limits: PackageLimits | None = None) -> None:
        self.path = Path(path)
        self.limits = limits or PackageLimits()
        self._decompressed = 0
        try:
            self._zip = zipfile.ZipFile(self.path)
        except zipfile.BadZipFile as exc:
            raise SourceStructureError(f"not a valid ZIP archive ({exc})", self.path) from exc
        try:
            self._entries = self._index_entries()
            content_types = self._content_types()
            self.document_part = self._resolve_document_part()
            self._check_main_content_type(content_types)
            self.styles_part = self._resolve_styles_part()
        except BaseException:
            self._zip.close()
            raise

    # --- lifecycle ------------------------------------------------------------------

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self, exc_type: type[BaseException] | None, exc: BaseException | None, tb: TracebackType | None
    ) -> None:
        self.close()

    def close(self) -> None:
        self._zip.close()

    @property
    def closed(self) -> bool:
        return self._zip.fp is None

    @property
    def decompressed_bytes(self) -> int:
        """Total bytes actually decompressed through this reader so far.

        Counts every read since construction (opening included), repeated reads
        of the same part, and the bytes of a read that then failed a limit. It
        never resets and stays available after ``close()``. This is the quantity
        ``limits.max_total_bytes`` bounds.
        """
        return self._decompressed

    # --- reading ----------------------------------------------------------------------

    def iter_part(self, part: str, *, max_bytes: int | None = None) -> Iterator[bytes]:
        """Yield the part's decompressed bytes in chunks of at most ``limits.chunk_bytes``.

        ``max_bytes`` may only lower ``limits.max_part_bytes``.
        """
        name = self._require(part, "part")
        limit = min(max_bytes or self.limits.max_part_bytes, self.limits.max_part_bytes)
        read = 0
        try:
            with self._zip.open(name) as stream:
                while chunk := stream.read(self.limits.chunk_bytes):
                    read += len(chunk)
                    self._decompressed += len(chunk)
                    if read > limit:
                        raise BufferLimitError(limit, read, None, self.path, "byte", name)
                    if self._decompressed > self.limits.max_total_bytes:
                        raise BufferLimitError(
                            self.limits.max_total_bytes, self._decompressed, None, self.path, "byte", name
                        )
                    yield chunk
        except (zipfile.BadZipFile, zlib.error, EOFError) as exc:
            raise SourceStructureError(f"corrupt compressed data ({exc})", self.path, name) from exc

    def iter_xml(self, part: str, *, max_bytes: int | None = None) -> Iterator[XmlEvent]:
        """Stream the part as secure XML events, parsing chunk by chunk.

        Memory is bounded by one chunk and the events it produces; character
        data may arrive as several consecutive ``text`` events.
        """
        return self._parse(part, self.iter_part(part, max_bytes=max_bytes))

    def read_part(self, part: str, *, max_bytes: int | None = None) -> bytes:
        """Return a small XML part's bytes, after checking its size and XML integrity.

        The limit defaults to ``limits.max_small_part_bytes``.
        """
        limit = min(max_bytes or self.limits.max_small_part_bytes, self.limits.max_small_part_bytes)
        data = b"".join(self.iter_part(part, max_bytes=limit))
        for _ in self._parse(part, [data]):
            pass
        return data

    # --- package structure ---------------------------------------------------------------

    def _index_entries(self) -> dict[str, zipfile.ZipInfo]:
        infos = self._zip.infolist()
        if len(infos) > self.limits.max_entries:
            raise SourceStructureError(
                f"package has {len(infos):,} entries; the limit is {self.limits.max_entries:,}", self.path
            )
        entries: dict[str, zipfile.ZipInfo] = {}
        for info in infos:
            name = info.filename
            segments = name.rstrip("/").split("/")
            if (
                not name
                or name.startswith("/")
                or "\\" in name
                or "\x00" in name
                or _DRIVE_LETTER.match(name)
                or any(segment in ("", ".", "..") for segment in segments)
            ):
                raise SourceStructureError(f"unsafe entry name {name!r}", self.path)
            if info.is_dir():
                continue
            if info.flag_bits & 0x1:
                raise SourceStructureError(f"entry {name!r} is encrypted", self.path)
            if info.compress_type not in _SUPPORTED_COMPRESSION:
                raise SourceStructureError(
                    f"entry {name!r} uses unsupported compression method {info.compress_type}", self.path
                )
            key = name.lower()
            if key in entries:
                raise SourceStructureError(f"duplicate entry name {name!r}", self.path)
            entries[key] = info
        return entries

    def _require(self, part: str, description: str) -> str:
        info = self._entries.get(part.lower())
        if info is None:
            raise SourceStructureError(f"{description} {part!r} is missing", self.path)
        return info.filename

    def _content_types(self) -> tuple[dict[str, str], dict[str, str]]:
        """``(overrides by lower-case part name, defaults by lower-case extension)``."""
        part = self._require(_CONTENT_TYPES, "content types part")
        overrides: dict[str, str] = {}
        defaults: dict[str, str] = {}
        for event in self._parse(part, [self.read_part(part)]):
            if event.kind != "start" or event.name not in (f"{{{_CONTENT_TYPES_NS}}}Override", f"{{{_CONTENT_TYPES_NS}}}Default"):
                continue
            is_override = event.name.endswith("}Override")
            key_attr = "PartName" if is_override else "Extension"
            key, content_type = event.attributes.get(key_attr), event.attributes.get("ContentType")
            if not key or not content_type:
                raise SourceStructureError(f"content type declaration is missing {key_attr} or ContentType", self.path, part)
            key = (unquote(key).lstrip("/") if is_override else key).lower()
            table = overrides if is_override else defaults
            if key in table:
                kind = "Override for part" if is_override else "Default for extension"
                raise SourceStructureError(f"ambiguous: duplicate {kind} {key!r}", self.path, part)
            table[key] = content_type
        return overrides, defaults

    def _check_main_content_type(self, content_types: tuple[dict[str, str], dict[str, str]]) -> None:
        overrides, defaults = content_types
        extension = posixpath.splitext(self.document_part)[1].lstrip(".").lower()
        content_type = overrides.get(self.document_part.lower()) or defaults.get(extension)
        if content_type is None:
            raise SourceStructureError(
                f"main document part {self.document_part!r} has no declared content type", self.path, _CONTENT_TYPES
            )
        if content_type.lower() != _DOCX_MAIN:
            raise SourceStructureError(
                f"main document part {self.document_part!r} has unsupported content type {content_type!r}; "
                f"expected {_DOCX_MAIN!r}",
                self.path,
                _CONTENT_TYPES,
            )

    def _relationships(self, rels_part: str) -> list[_Relationship]:
        relationships: list[_Relationship] = []
        seen: set[str] = set()
        data = self.read_part(rels_part)
        for event in self._parse(rels_part, [data]):
            if event.kind != "start" or event.name != _RELATIONSHIP:
                continue
            attrs = event.attributes
            rel_id, rel_type, target = attrs.get("Id"), attrs.get("Type"), attrs.get("Target")
            if not rel_id or not rel_type or target is None:
                raise SourceStructureError("relationship is missing Id, Type or Target", self.path, rels_part)
            if rel_id in seen:
                raise SourceStructureError(f"duplicate relationship Id {rel_id!r}", self.path, rels_part)
            seen.add(rel_id)
            relationships.append(_Relationship(rel_id, rel_type, target, attrs.get("TargetMode") == "External"))
        return relationships

    def _single(self, relationships: list[_Relationship], rel_type: str, rels_part: str) -> _Relationship | None:
        matches = [r for r in relationships if r.type == rel_type]
        if len(matches) > 1:
            ids = ", ".join(r.id for r in matches)
            raise SourceStructureError(f"ambiguous: several {rel_type.rsplit('/', 1)[-1]} relationships ({ids})", self.path, rels_part)
        return matches[0] if matches else None

    def _resolve_target(self, relationship: _Relationship, source_dir: str, rels_part: str) -> str:
        """Package-relative part name for an internal relationship target."""
        if relationship.external:
            raise SourceStructureError(f"relationship {relationship.id!r} must be internal, not external", self.path, rels_part)
        parsed = urlsplit(relationship.target)
        path = unquote(parsed.path)
        if parsed.scheme or parsed.netloc or parsed.query or parsed.fragment or not path or "\\" in path or "\x00" in path:
            raise SourceStructureError(
                f"relationship {relationship.id!r} target {relationship.target!r} is not a package part", self.path, rels_part
            )
        joined = path[1:] if path.startswith("/") else posixpath.join(source_dir, path)
        normalised = posixpath.normpath(joined)
        if normalised in (".", "..") or normalised.startswith(("../", "/")):
            raise SourceStructureError(
                f"relationship {relationship.id!r} target {relationship.target!r} escapes the package root",
                self.path,
                rels_part,
            )
        return normalised

    def _resolve_document_part(self) -> str:
        rels_part = self._require(_ROOT_RELATIONSHIPS, "package relationships part")
        relationships = self._relationships(rels_part)
        relationship = self._single(relationships, _OFFICE_DOCUMENT, rels_part)
        if relationship is None:
            if any(r.type.startswith(_STRICT_RELATIONSHIP_PREFIX) for r in relationships):
                raise SourceStructureError("Strict OOXML packages are not supported", self.path, rels_part)
            raise SourceStructureError("no officeDocument relationship", self.path, rels_part)
        target = self._resolve_target(relationship, "", rels_part)
        return self._require(target, "main document part")

    def _resolve_styles_part(self) -> str | None:
        directory, name = posixpath.split(self.document_part)
        rels_key = posixpath.join(directory, "_rels", f"{name}.rels")
        if rels_key.lower() not in self._entries:
            return None  # no document relationships, so no styles relationship
        rels_part = self._entries[rels_key.lower()].filename
        relationship = self._single(self._relationships(rels_part), _STYLES, rels_part)
        if relationship is None:
            return None
        target = self._resolve_target(relationship, directory, rels_part)
        if target.lower() not in self._entries:
            raise SourceStructureError(
                f"styles relationship {relationship.id!r} targets missing part {target!r}", self.path, rels_part
            )
        return self._entries[target.lower()].filename

    # --- XML -------------------------------------------------------------------------------

    def _parse(self, part: str, chunks: Iterable[bytes]) -> Iterator[XmlEvent]:
        pending: list[XmlEvent] = []
        parser = expat.ParserCreate(namespace_separator="}")
        parser.buffer_text = True
        parser.SetParamEntityParsing(expat.XML_PARAM_ENTITY_PARSING_NEVER)

        def reject(reason: str):  # noqa: ANN202 - Expat handler factory
            def handler(*_: object) -> None:
                raise _UnsafeXml(reason)

            return handler

        parser.StartDoctypeDeclHandler = reject("DOCTYPE declarations are not allowed")
        parser.EntityDeclHandler = reject("entity declarations are not allowed")
        parser.ExternalEntityRefHandler = reject("external entities are not allowed")
        parser.StartElementHandler = lambda name, attrs: pending.append(
            XmlEvent("start", _clark(name), {_clark(k): v for k, v in attrs.items()})
        )
        parser.EndElementHandler = lambda name: pending.append(XmlEvent("end", _clark(name)))
        parser.CharacterDataHandler = lambda data: pending.append(XmlEvent("text", text=data))
        parser.StartNamespaceDeclHandler = lambda prefix, uri: pending.append(
            XmlEvent("start_namespace", prefix or "", text=uri or "")
        )
        parser.EndNamespaceDeclHandler = lambda prefix: pending.append(XmlEvent("end_namespace", prefix or ""))

        for chunk in chunks:
            self._feed(parser, part, chunk, final=False)
            yield from pending
            pending.clear()
        self._feed(parser, part, b"", final=True)
        yield from pending

    def _feed(self, parser: expat.XMLParserType, part: str, data: bytes, *, final: bool) -> None:
        try:
            parser.Parse(data, final)
        except expat.ExpatError as exc:
            raise SourceStructureError(
                f"malformed XML: {expat.ErrorString(exc.code)}", self.path, part, exc.lineno, exc.offset + 1
            ) from exc
        except _UnsafeXml as exc:
            raise SourceStructureError(
                str(exc), self.path, part, parser.CurrentLineNumber, parser.CurrentColumnNumber + 1
            ) from None


def _clark(name: str) -> str:
    """Expat's ``namespace}local`` to Clark notation ``{namespace}local``."""
    return "{" + name if "}" in name else name
