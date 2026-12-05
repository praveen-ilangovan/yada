"""Safe, read-only access to DOCX packages (OPC parts inside a ZIP archive).

Adapted from the ``yada_research`` DOCX package reader. The package is untrusted
input; this module only provides safe part access and XML integrity, and knows
nothing about paragraphs or blocks.

Guarantees:

- Nothing is extracted to disk, and every ZIP member is read in bounded chunks,
  counted against limits on the bytes *actually* decompressed, never against
  sizes the archive declares.
- The archive is rejected if it has too many entries, unsafe or duplicate entry
  names (compared case-insensitively, as OPC part names are), encrypted entries,
  or compression other than stored/deflate.
- Parts are found through relationships (``_rels/.rels``, then the main part's
  relationships). Targets are resolved relative to their source part and rejected
  if they are external, escape the package root, or are ambiguous.
- Every XML part is parsed with Expat and rejected if it is malformed or contains
  a DOCTYPE, an entity declaration or an external entity reference.
- The main part must have the DOCX (Transitional) main-document content type, so
  macro-enabled documents, templates and Strict OOXML packages are rejected.

Every failure is a ``ParseError`` naming the part (and, for XML, line and column).
"""

import io
import posixpath
import re
import shutil
import tempfile
import zipfile
import zlib
from collections.abc import Iterable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from types import MappingProxyType, TracebackType
from typing import IO, BinaryIO, NamedTuple, Self
from urllib.parse import unquote, urlsplit
from xml.parsers import expat
from xml.sax.saxutils import quoteattr

from yada.parsers import ParseError

_MiB = 1024 * 1024

_RELATIONSHIPS_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
_RELATIONSHIP = f"{{{_RELATIONSHIPS_NS}}}Relationship"
_REL_TYPES = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/"
OFFICE_DOCUMENT = _REL_TYPES + "officeDocument"
STYLES, FOOTNOTES, ENDNOTES, HEADER, FOOTER = (
    _REL_TYPES + name for name in ("styles", "footnotes", "endnotes", "header", "footer")
)
COMMENTS_REL = _REL_TYPES + "comments"
_STRICT_RELATIONSHIP_PREFIX = "http://purl.oclc.org/ooxml/officeDocument/relationships/"
_CONTENT_TYPES = "[Content_Types].xml"
_CONTENT_TYPES_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
_DOCX_MAIN = "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"
_ROOT_RELATIONSHIPS = "_rels/.rels"
_SUPPORTED_COMPRESSION = {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED}
_DRIVE_LETTER = re.compile(r"^[A-Za-z]:")
_START_TAG = re.compile(rb"<(?:[^>\"']|\"[^\"]*\"|'[^']*')*>")  # quoted attribute values may hold ">"


@dataclass(frozen=True, slots=True)
class PackageLimits:
    """Limits on untrusted packages. Byte limits count actually decompressed bytes.

    Defaults are generous for real documents but stop hostile ones early: typical
    packages have tens of parts; relationship, content-type and style parts are
    kilobytes; ``document.xml`` for a very long book is tens of megabytes.
    ``max_total_bytes`` is a budget for everything one reader decompresses.
    """

    max_entries: int = 10_000
    max_small_part_bytes: int = 16 * _MiB
    max_part_bytes: int = 256 * _MiB
    max_total_bytes: int = 1024 * _MiB
    chunk_bytes: int = 64 * 1024


class XmlEvent(NamedTuple):
    """One XML parse event; names use Clark notation (``{namespace}local``)."""

    kind: str  # "start", "end" or "text"
    name: str = ""
    attributes: Mapping[str, str] = MappingProxyType({})
    text: str = ""


class LocatedEvent(NamedTuple):
    """An ``XmlEvent`` and where its markup is in the part's bytes.

    A start event's start tag begins at ``start``; an end event's element ends just before
    ``end`` (after its end tag, or after the start tag of an empty element). ``namespaces``
    are the declarations a start tag makes (prefix, ``""`` for the default, to URI). Text
    events have ``start`` and ``end`` of -1.
    """

    event: XmlEvent
    start: int
    end: int
    namespaces: Mapping[str, str] = MappingProxyType({})


@dataclass(slots=True)
class LocatedXml:
    """A part's bytes as they are read by ``DocxPackage.iter_located_xml``.

    ``source`` holds every byte read so far, so every byte of every event yielded so far;
    ``encoding`` is the one the part's XML declaration names, if it has one.
    """

    source: bytearray
    encoding: str | None = None


class _Relationship(NamedTuple):
    id: str
    type: str
    target: str
    external: bool


_NO_NAMESPACES: Mapping[str, str] = MappingProxyType({})


class _UnsafeXml(Exception):
    pass


_SPOOL_IN_MEMORY_BYTES = 16 * 1024 * 1024


@contextmanager
def seekable(stream: BinaryIO) -> Iterator[IO[bytes]]:
    """``stream`` itself if it can seek, else a temporary copy that can: a ZIP package needs random
    access, and a streamed source (e.g. from object storage) has none."""
    if stream.seekable():
        yield stream
        return
    with tempfile.SpooledTemporaryFile(max_size=_SPOOL_IN_MEMORY_BYTES) as copy:
        shutil.copyfileobj(stream, copy)
        copy.seek(0)
        yield copy


class DocxPackage:
    """Validated access to the parts of one DOCX package. Use as a context manager.

    Opening validates the archive, content types and relationships, and resolves
    ``document_part``. Part names are the archive's own entry names.
    """

    def __init__(self, file: IO[bytes], limits: PackageLimits | None = None) -> None:
        self.limits = limits or PackageLimits()
        self._decompressed = 0
        try:
            self._zip = zipfile.ZipFile(file)
        except (zipfile.BadZipFile, OSError, ValueError) as error:
            raise ParseError(f"not a valid DOCX (ZIP) package: {error}") from error
        try:
            self._entries = self._index_entries()
            content_types = self._content_types()
            self._package_relationships = self._relationships(
                self._require(_ROOT_RELATIONSHIPS, "package relationships part")
            )
            self.document_part = self._resolve_document_part()
            self._check_main_content_type(content_types)
            self._document_relationships = self._relationships_of(self.document_part)
        except BaseException:
            self._zip.close()
            raise

    def __enter__(self) -> Self:
        return self

    def __exit__(self, kind: type[BaseException] | None, error: BaseException | None, tb: TracebackType | None) -> None:
        self._zip.close()

    def related_parts(self, relationship_type: str) -> list[str]:
        """Parts the main document part relates to with ``relationship_type``, in relationship order."""
        directory = posixpath.dirname(self.document_part)
        rels_part = _rels_part(self.document_part)
        parts = []
        for relationship in self._document_relationships:
            if relationship.type == relationship_type:
                target = self._resolve_target(relationship, directory, rels_part)
                parts.append(self._require(target, f"{relationship_type.rsplit('/', 1)[-1]} part"))
        return parts

    def related_part(self, relationship_type: str) -> str | None:
        """The single part related with ``relationship_type``, or ``None``; several is an error."""
        parts = self.related_parts(relationship_type)
        if len(parts) > 1:
            raise ParseError(f"ambiguous DOCX package: several {relationship_type.rsplit('/', 1)[-1]} parts")
        return parts[0] if parts else None

    def package_parts(self, relationship_type: str) -> list[str]:
        """Parts the package itself relates to with ``relationship_type`` (``_rels/.rels``: e.g. its document
        properties), in relationship order. Raises ``ParseError`` for a target that is not a part of the package."""
        rels_part = self._require(_ROOT_RELATIONSHIPS, "package relationships part")
        return [
            self._require(
                self._resolve_target(relationship, "", rels_part), f"{relationship_type.rsplit('/', 1)[-1]} part"
            )
            for relationship in self._package_relationships
            if relationship.type == relationship_type
        ]

    def iter_small_xml(self, part: str) -> Iterator[XmlEvent]:
        """``iter_xml`` for a part expected to be small (as relationship and content-type parts are), within
        ``max_small_part_bytes``."""
        return self._parse(part, self._iter_part(part, self.limits.max_small_part_bytes))

    def iter_xml(self, part: str) -> Iterator[XmlEvent]:
        """Stream a part as secure XML events, chunk by chunk."""
        return self._parse(part, self._iter_part(part, self.limits.max_part_bytes))

    def iter_located_xml(self, part: str, located: LocatedXml) -> Iterator[LocatedEvent]:
        """Stream a part as secure XML events, each with where it is in the part's bytes, which
        are added to ``located.source`` as they are read."""
        return self._parse_located(part, self._iter_part(part, self.limits.max_part_bytes), located)

    def rewritten(self, part: str, data: bytes) -> bytes:
        """The package with ``part``'s bytes replaced by ``data``: every other entry is copied as it is (read within
        the limits, as every part is, and written again with its own name, date and compression)."""
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w") as target:
            for info in self._zip.infolist():
                if info.is_dir():
                    target.writestr(info, b"")
                elif info.filename == part:
                    target.writestr(info, data)
                else:
                    target.writestr(info, b"".join(self._iter_part(info.filename, self.limits.max_part_bytes)))
        return out.getvalue()

    # --- reading ---------------------------------------------------------------------

    def _iter_part(self, part: str, limit: int) -> Iterator[bytes]:
        name = self._require(part, "part")
        read = 0
        try:
            with self._zip.open(name) as stream:
                while chunk := stream.read(self.limits.chunk_bytes):
                    read += len(chunk)
                    self._decompressed += len(chunk)
                    if read > limit:
                        raise ParseError(f"DOCX part {name!r} exceeds {limit:,} decompressed bytes")
                    if self._decompressed > self.limits.max_total_bytes:
                        raise ParseError(
                            f"DOCX package exceeds {self.limits.max_total_bytes:,} decompressed bytes (at {name!r})"
                        )
                    yield chunk
        except (zipfile.BadZipFile, zlib.error, EOFError) as error:
            raise ParseError(f"corrupt compressed data in DOCX part {name!r}: {error}") from error

    def _read_small(self, part: str) -> bytes:
        return b"".join(self._iter_part(part, self.limits.max_small_part_bytes))

    # --- package structure -------------------------------------------------------------

    def _index_entries(self) -> dict[str, zipfile.ZipInfo]:
        infos = self._zip.infolist()
        if len(infos) > self.limits.max_entries:
            raise ParseError(f"DOCX package has {len(infos):,} entries; the limit is {self.limits.max_entries:,}")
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
                raise ParseError(f"DOCX package has an unsafe entry name {name!r}")
            if info.is_dir():
                continue
            if info.flag_bits & 0x1:
                raise ParseError(f"DOCX entry {name!r} is encrypted")
            if info.compress_type not in _SUPPORTED_COMPRESSION:
                raise ParseError(f"DOCX entry {name!r} uses unsupported compression method {info.compress_type}")
            key = name.lower()
            if key in entries:
                raise ParseError(f"DOCX package has a duplicate entry name {name!r}")
            entries[key] = info
        return entries

    def _require(self, part: str, description: str) -> str:
        info = self._entries.get(part.lower())
        if info is None:
            raise ParseError(f"DOCX {description} {part!r} is missing")
        return info.filename

    def _content_types(self) -> tuple[dict[str, str], dict[str, str]]:
        """``(overrides by lower-case part name, defaults by lower-case extension)``."""
        part = self._require(_CONTENT_TYPES, "content types part")
        overrides: dict[str, str] = {}
        defaults: dict[str, str] = {}
        override, default = f"{{{_CONTENT_TYPES_NS}}}Override", f"{{{_CONTENT_TYPES_NS}}}Default"
        for event in self._parse(part, [self._read_small(part)]):
            if event.kind != "start" or event.name not in (override, default):
                continue
            is_override = event.name == override
            key_attribute = "PartName" if is_override else "Extension"
            key, content_type = event.attributes.get(key_attribute), event.attributes.get("ContentType")
            if not key or not content_type:
                raise ParseError(f"DOCX content type declaration is missing {key_attribute} or ContentType")
            key = (unquote(key).lstrip("/") if is_override else key).lower()
            table = overrides if is_override else defaults
            if key in table:
                raise ParseError(f"ambiguous DOCX content types: duplicate declaration for {key!r}")
            table[key] = content_type
        return overrides, defaults

    def _check_main_content_type(self, content_types: tuple[dict[str, str], dict[str, str]]) -> None:
        overrides, defaults = content_types
        extension = posixpath.splitext(self.document_part)[1].lstrip(".").lower()
        content_type = overrides.get(self.document_part.lower()) or defaults.get(extension)
        if content_type is None or content_type.lower() != _DOCX_MAIN:
            raise ParseError(
                f"DOCX main part {self.document_part!r} has content type {content_type!r}; expected {_DOCX_MAIN!r} "
                "(macro-enabled documents and templates are not supported)"
            )

    def _relationships(self, rels_part: str) -> list[_Relationship]:
        relationships: list[_Relationship] = []
        seen: set[str] = set()
        for event in self._parse(rels_part, [self._read_small(rels_part)]):
            if event.kind != "start" or event.name != _RELATIONSHIP:
                continue
            attributes = event.attributes
            rel_id, rel_type, target = attributes.get("Id"), attributes.get("Type"), attributes.get("Target")
            if not rel_id or not rel_type or target is None:
                raise ParseError(f"DOCX relationship in {rels_part!r} is missing Id, Type or Target")
            if rel_id in seen:
                raise ParseError(f"DOCX relationship Id {rel_id!r} is duplicated in {rels_part!r}")
            seen.add(rel_id)
            relationships.append(_Relationship(rel_id, rel_type, target, attributes.get("TargetMode") == "External"))
        return relationships

    def _relationships_of(self, part: str) -> list[_Relationship]:
        rels_part = _rels_part(part)
        info = self._entries.get(rels_part.lower())
        return self._relationships(info.filename) if info is not None else []

    def _resolve_target(self, relationship: _Relationship, source_dir: str, rels_part: str) -> str:
        """Package-relative part name for an internal relationship target."""
        where = f"relationship {relationship.id!r} in {rels_part!r}"
        if relationship.external:
            raise ParseError(f"DOCX {where} must be internal, not external")
        parsed = urlsplit(relationship.target)
        path = unquote(parsed.path)
        if (
            parsed.scheme
            or parsed.netloc
            or parsed.query
            or parsed.fragment
            or not path
            or "\\" in path
            or "\x00" in path
        ):
            raise ParseError(f"DOCX {where} target {relationship.target!r} is not a package part")
        normalised = posixpath.normpath(path[1:] if path.startswith("/") else posixpath.join(source_dir, path))
        if normalised in (".", "..") or normalised.startswith(("../", "/")):
            raise ParseError(f"DOCX {where} target {relationship.target!r} escapes the package root")
        return normalised

    def _resolve_document_part(self) -> str:
        rels_part = self._require(_ROOT_RELATIONSHIPS, "package relationships part")
        relationships = self._package_relationships
        matches = [r for r in relationships if r.type == OFFICE_DOCUMENT]
        if len(matches) > 1:
            raise ParseError("ambiguous DOCX package: several officeDocument relationships")
        if not matches:
            if any(r.type.startswith(_STRICT_RELATIONSHIP_PREFIX) for r in relationships):
                raise ParseError("Strict OOXML DOCX packages are not supported")
            raise ParseError("DOCX package has no officeDocument relationship")
        return self._require(self._resolve_target(matches[0], "", rels_part), "main document part")

    # --- XML --------------------------------------------------------------------------

    @staticmethod
    def _secure_parser() -> expat.XMLParserType:
        parser = expat.ParserCreate(namespace_separator="}")
        parser.buffer_text = True
        parser.SetParamEntityParsing(expat.XML_PARAM_ENTITY_PARSING_NEVER)

        def reject(reason: str):  # type: ignore[no-untyped-def]  # Expat handler factory
            def handler(*_: object) -> None:
                raise _UnsafeXml(reason)

            return handler

        parser.StartDoctypeDeclHandler = reject("DOCTYPE declarations are not allowed")
        parser.EntityDeclHandler = reject("entity declarations are not allowed")
        parser.ExternalEntityRefHandler = reject("external entities are not allowed")
        return parser

    @staticmethod
    def _parse(part: str, chunks: Iterable[bytes]) -> Iterator[XmlEvent]:
        pending: list[XmlEvent] = []
        parser = DocxPackage._secure_parser()
        parser.StartElementHandler = lambda name, attributes: pending.append(
            XmlEvent("start", _clark(name), {_clark(key): value for key, value in attributes.items()})
        )
        parser.EndElementHandler = lambda name: pending.append(XmlEvent("end", _clark(name)))
        parser.CharacterDataHandler = lambda data: pending.append(XmlEvent("text", text=data))

        for chunk in chunks:
            DocxPackage._feed(parser, part, chunk, final=False)
            yield from pending
            pending.clear()
        DocxPackage._feed(parser, part, b"", final=True)
        yield from pending

    def _parse_located(self, part: str, chunks: Iterable[bytes], located: LocatedXml) -> Iterator[LocatedEvent]:
        """``_parse``, locating each event: Expat gives the byte index where an event's markup
        begins, and the end of an element is found from it in the bytes already read."""
        pending: list[LocatedEvent] = []
        parser = self._secure_parser()
        source = located.source
        opened: list[int] = []  # start offsets of the open elements
        declared: dict[str, str] = {}  # declarations for the next start tag
        just_started: int | None = None  # the start offset of the element started by the last event, if any

        def declare(prefix: str | None, uri: str) -> None:
            declared[prefix or ""] = uri

        def start(name: str, attributes: dict[str, str]) -> None:
            nonlocal declared, just_started
            index = parser.CurrentByteIndex
            event = XmlEvent("start", _clark(name), {_clark(key): value for key, value in attributes.items()})
            pending.append(LocatedEvent(event, index, -1, declared or _NO_NAMESPACES))
            declared = {}
            opened.append(index)
            just_started = index

        def end(name: str) -> None:
            nonlocal just_started
            begun = opened.pop()
            end = -1
            if just_started == begun:  # nothing inside it: perhaps an empty element (<a/>)
                tag = _START_TAG.match(source, begun)
                if tag is not None and tag.group().endswith(b"/>"):
                    end = tag.end()
            if end < 0:  # after its end tag, which starts where Expat says
                end = source.index(b">", parser.CurrentByteIndex) + 1
            pending.append(LocatedEvent(XmlEvent("end", _clark(name)), begun, end))
            just_started = None

        def text(data: str) -> None:
            nonlocal just_started
            pending.append(LocatedEvent(XmlEvent("text", text=data), -1, -1))
            just_started = None

        def declaration(_version: str | None, encoding: str | None, _standalone: int) -> None:
            located.encoding = encoding

        parser.StartNamespaceDeclHandler = declare
        parser.StartElementHandler = start
        parser.EndElementHandler = end
        parser.CharacterDataHandler = text
        parser.XmlDeclHandler = declaration

        for chunk in chunks:
            source += chunk
            self._feed(parser, part, chunk, final=False)
            yield from pending
            pending.clear()
        self._feed(parser, part, b"", final=True)
        yield from pending

    @staticmethod
    def _feed(parser: expat.XMLParserType, part: str, data: bytes, *, final: bool) -> None:
        try:
            parser.Parse(data, final)
        except expat.ExpatError as error:
            raise ParseError(
                f"malformed XML in DOCX part {part!r} at line {error.lineno}, column {error.offset + 1}: "
                f"{expat.ErrorString(error.code)}"
            ) from error
        except _UnsafeXml as error:
            raise ParseError(f"unsafe XML in DOCX part {part!r} at line {parser.CurrentLineNumber}: {error}") from None


def iter_fragment_xml(data: bytes, namespaces: Mapping[str, str], encoding: str | None) -> Iterator[XmlEvent]:
    """Secure XML events for a fragment cut from a part (e.g. a block's content), without a root.

    ``data`` is in the part's ``encoding`` (UTF-8 when ``None``) and may hold several top-level
    elements; ``namespaces`` are the declarations in scope where it was cut (prefix, ``""`` for
    the default, to URI). Raises ``ParseError`` if the fragment is malformed or unsafe.
    """
    try:
        text = data.decode(encoding or "utf-8")
    except (LookupError, UnicodeDecodeError) as error:
        raise ParseError(f"DOCX fragment cannot be decoded as {encoding or 'utf-8'}: {error}") from error
    declarations = "".join(
        f" xmlns{':' + prefix if prefix else ''}={quoteattr(uri)}" for prefix, uri in namespaces.items()
    )
    wrapped = f"<fragment{declarations}>{text}</fragment>".encode()
    events = list(DocxPackage._parse("fragment", [wrapped]))
    return iter(events[1:-1])  # without the wrapper's own start and end


def _rels_part(part: str) -> str:
    directory, name = posixpath.split(part)
    return posixpath.join(directory, "_rels", f"{name}.rels")


def _clark(name: str) -> str:
    """Expat's ``namespace}local`` to Clark notation ``{namespace}local``."""
    return "{" + name if "}" in name else name
