### 1. Semantic search

`search_collection` `{"query": "Which fs constant gives write permission to the group?", "method": "semantic", "limit": 2}`

```text
search_collection "Which fs constant gives write permission to the group?" (semantic): 1289 FEU(s) in all; part 1: 2 returned (1-2), 2 not returned before in this turn; more follow

[S1] [D1] document-004.md > [H1] File system > [H2] Callback API > [H3] `fs.chmod(path, mode, callback)` > [H4] File modes · Table · score 0.72
| Constant               | Octal   | Description              |
| ---------------------- | ------- | ------------------------ |
| `fs.constants.S_IRUSR` | `0o400` | read by owner            |
| `fs.constants.S_IWUSR` | `0o200` | write by owner           |
| `fs.constants.S_IXUSR` | `0o100` | execute/search by owner  |
| `fs.constants.S_IRGRP` | `0o40`  | read by group            |
| `fs.constants.S_IWGRP` | `0o20`  | write by group           |
| `fs.constants.S_IXGRP` | `0o10`  | execute/search by group  |
| `fs.constants.S_IROTH` | `0o4`   | read by others           |
| `fs.constants.S_IWOTH` | `0o2`   | write by others          |
| `fs.constants.S_IXOTH` | `0o1`   | execute/search by others |

[S2] [D1] document-004.md > [H1] File system > [H2] Callback API > [H3] `fs.chmod(path, mode, callback)` > [H4] File modes · Text · score 0.68
For example, the octal value `0o765` means:

* The owner may read, write, and execute the file.
* The group may read and write the file.
* Others may read and execute the file.

When using raw numbers where file modes are expected, any value larger than
`0o777` may result in platform-specific behaviors that are not supported to work
consistently. Therefore constants like `S_ISVTX`, `S_ISGID`, or `S_ISUID` are
not exposed in `fs.constants`.

Caveats: on Windows only the write permission can be changed, and the
distinction among the permissions of group, owner, or others is not
implemented.

(more: search_collection with the same arguments and part 2)
```

### 2. Lexical search

`search_collection` `{"query": "octal", "method": "lexical", "limit": 5}`

```text
search_collection "octal" (lexical, match all, relevance): 3 FEU(s) in all; part 1: 3 returned (1-3), 1 not returned before in this turn; no more

[S3] [D1] document-004.md > [H1] File system > [H2] Callback API > [H3] `fs.chmod(path, mode, callback)` > [H4] File modes · Text · score 7.79 · 1 occurrence(s)
An easier method of constructing the `mode` is to use a sequence of three
octal digits (e.g. `765`). The left-most digit (`7` in the example), specifies
the permissions for the file owner. The middle digit (`6` in the example),
specifies permissions for the group. The right-most digit (`5` in the example),
specifies the permissions for others.

[S1] [D1] document-004.md > [H1] File system > [H2] Callback API > [H3] `fs.chmod(path, mode, callback)` > [H4] File modes · Table · score 7.28 · 1 occurrence(s)
| Constant               | Octal   | Description              |
| ---------------------- | ------- | ------------------------ |
| `fs.constants.S_IRUSR` | `0o400` | read by owner            |
| `fs.constants.S_IWUSR` | `0o200` | write by owner           |
| `fs.constants.S_IXUSR` | `0o100` | execute/search by owner  |
| `fs.constants.S_IRGRP` | `0o40`  | read by group            |
| `fs.constants.S_IWGRP` | `0o20`  | write by group           |
| `fs.constants.S_IXGRP` | `0o10`  | execute/search by group  |
| `fs.constants.S_IROTH` | `0o4`   | read by others           |
| `fs.constants.S_IWOTH` | `0o2`   | write by others          |
| `fs.constants.S_IXOTH` | `0o1`   | execute/search by others |

[S2] [D1] document-004.md > [H1] File system > [H2] Callback API > [H3] `fs.chmod(path, mode, callback)` > [H4] File modes · Text · score 6.80 · 1 occurrence(s)
For example, the octal value `0o765` means:

* The owner may read, write, and execute the file.
* The group may read and write the file.
* Others may read and execute the file.

When using raw numbers where file modes are expected, any value larger than
`0o777` may result in platform-specific behaviors that are not supported to work
consistently. Therefore constants like `S_ISVTX`, `S_ISGID`, or `S_ISUID` are
not exposed in `fs.constants`.

Caveats: on Windows only the write permission can be changed, and the
distinction among the permissions of group, owner, or others is not
implemented.
```

### TEXT 3. Block type and source block: read_document from the FEU

`read_document` `{"start": "S2", "chars": 700}`

```text
read_document [D1] document-004.md from [S2], part 1; more follow
(in [H1] File system > [H2] Callback API > [H3] `fs.chmod(path, mode, callback)` > [H4] File modes)
    [S4] body
For example, the octal value `0o765` means:
    [S5] body
* The owner may read, write, and execute the file.
* The group may read and write the file.
* Others may read and execute the file.
    [S6] body
When using raw numbers where file modes are expected, any value larger than
`0o777` may result in platform-specific behaviors that are not supported to work
consistently. Therefore constants like `S_ISVTX`, `S_ISGID`, or `S_ISUID` are
not exposed in `fs.constants`.
    [S7] body
Caveats: on Windows only the write permission can be changed, and the
distinction among the permissions of group, owner, or others is not
implemented.
[H5] `fs.chown(path, uid, gid, callback)`
(more: read_document with the same arguments and part 2)
```

### TEXT 4. navigate_document children

`navigate_document` `{"start": "S2", "to": "children"}`

```text
error: S2 is an FEU, a unit of discovery, not a block of the document: navigate_document moves from a document, a section or a block, and did not move. The FEU's first source block:
[S4] body: For example, the octal value `0o765` means:
```

### TEXT 5. navigate_document previous_block

`navigate_document` `{"start": "S2", "to": "previous_block"}`

```text
error: S2 is an FEU, a unit of discovery, not a block of the document: navigate_document moves from a document, a section or a block, and did not move. The FEU's first source block:
[S4] body: For example, the octal value `0o765` means:
```

### TEXT 6. navigate_document next_block

`navigate_document` `{"start": "S2", "to": "next_block"}`

```text
error: S2 is an FEU, a unit of discovery, not a block of the document: navigate_document moves from a document, a section or a block, and did not move. The FEU's first source block:
[S4] body: For example, the octal value `0o765` means:
```

### TEXT 7. navigate_document previous_sibling

`navigate_document` `{"start": "S2", "to": "previous_sibling"}`

```text
error: S2 is an FEU, a unit of discovery, not a block of the document: navigate_document moves from a document, a section or a block, and did not move. The FEU's first source block:
[S4] body: For example, the octal value `0o765` means:
```

### TEXT 8. navigate_document next_sibling

`navigate_document` `{"start": "S2", "to": "next_sibling"}`

```text
error: S2 is an FEU, a unit of discovery, not a block of the document: navigate_document moves from a document, a section or a block, and did not move. The FEU's first source block:
[S4] body: For example, the octal value `0o765` means:
```

### TEXT 9. navigate_document parent

`navigate_document` `{"start": "S2", "to": "parent"}`

```text
error: S2 is an FEU, a unit of discovery, not a block of the document: navigate_document moves from a document, a section or a block, and did not move. The FEU's first source block:
[S4] body: For example, the octal value `0o765` means:
```

### TEXT 10. read_section from the FEU

`read_section` `{"section": "S2", "chars": 1500}`

```text
read_section [H4] File modes ([D1] document-004.md), the section of [S2], part 1; more follow
[H4] File modes
  [S8] body
The `mode` argument used in both the `fs.chmod()` and `fs.chmodSync()`
methods is a numeric bitmask created using a logical OR of the following
constants:
  [S9] table (text/markdown source)
| Constant               | Octal   | Description              |
| ---------------------- | ------- | ------------------------ |
| `fs.constants.S_IRUSR` | `0o400` | read by owner            |
| `fs.constants.S_IWUSR` | `0o200` | write by owner           |
| `fs.constants.S_IXUSR` | `0o100` | execute/search by owner  |
| `fs.constants.S_IRGRP` | `0o40`  | read by group            |
| `fs.constants.S_IWGRP` | `0o20`  | write by group           |
| `fs.constants.S_IXGRP` | `0o10`  | execute/search by group  |
| `fs.constants.S_IROTH` | `0o4`   | read by others           |
| `fs.constants.S_IWOTH` | `0o2`   | write by others          |
| `fs.constants.S_IXOTH` | `0o1`   | execute/search by others |

  [S10] body
An easier method of constructing the `mode` is to use a sequence of three
octal digits (e.g. `765`). The left-most digit (`7` in the example), specifies
the permissions for the file owner. The middle digit (`6` in the example),
specifies permissions for the group. The right-most digit (`5` in the example),
specifies the permissions for others.
(more: read_section with the same arguments and part 2)
```

### TEXT 11. The FEU again: list_feus over its section

`list_feus` `{"scope": "H4", "limit": 6}`

```text
list_feus [H4] File modes: 5 FEU(s) in all; part 1: 5 returned (1-5), 2 not returned before in this turn; no more

[S11] [D1] document-004.md > [H1] File system > [H2] Callback API > [H3] `fs.chmod(path, mode, callback)` > [H4] File modes · Text
File modes

The `mode` argument used in both the `fs.chmod()` and `fs.chmodSync()`
methods is a numeric bitmask created using a logical OR of the following
constants:

[S1] [D1] document-004.md > [H1] File system > [H2] Callback API > [H3] `fs.chmod(path, mode, callback)` > [H4] File modes · Table
| Constant               | Octal   | Description              |
| ---------------------- | ------- | ------------------------ |
| `fs.constants.S_IRUSR` | `0o400` | read by owner            |
| `fs.constants.S_IWUSR` | `0o200` | write by owner           |
| `fs.constants.S_IXUSR` | `0o100` | execute/search by owner  |
| `fs.constants.S_IRGRP` | `0o40`  | read by group            |
| `fs.constants.S_IWGRP` | `0o20`  | write by group           |
| `fs.constants.S_IXGRP` | `0o10`  | execute/search by group  |
| `fs.constants.S_IROTH` | `0o4`   | read by others           |
| `fs.constants.S_IWOTH` | `0o2`   | write by others          |
| `fs.constants.S_IXOTH` | `0o1`   | execute/search by others |

[S3] [D1] document-004.md > [H1] File system > [H2] Callback API > [H3] `fs.chmod(path, mode, callback)` > [H4] File modes · Text
An easier method of constructing the `mode` is to use a sequence of three
octal digits (e.g. `765`). The left-most digit (`7` in the example), specifies
the permissions for the file owner. The middle digit (`6` in the example),
specifies permissions for the group. The right-most digit (`5` in the example),
specifies the permissions for others.

[S12] [D1] document-004.md > [H1] File system > [H2] Callback API > [H3] `fs.chmod(path, mode, callback)` > [H4] File modes · Table
| Number | Description              |
| ------ | ------------------------ |
| `7`    | read, write, and execute |
| `6`    | read and write           |
| `5`    | read and execute         |
| `4`    | read only                |
| `3`    | write and execute        |
| `2`    | write only               |
| `1`    | execute only             |
| `0`    | no permission            |

[S2] [D1] document-004.md > [H1] File system > [H2] Callback API > [H3] `fs.chmod(path, mode, callback)` > [H4] File modes · Text
For example, the octal value `0o765` means:

* The owner may read, write, and execute the file.
* The group may read and write the file.
* Others may read and execute the file.

When using raw numbers where file modes are expected, any value larger than
`0o777` may result in platform-specific behaviors that are not supported to work
consistently. Therefore constants like `S_ISVTX`, `S_ISGID`, or `S_ISUID` are
not exposed in `fs.constants`.

Caveats: on Windows only the write permission can be changed, and the
distinction among the permissions of group, owner, or others is not
implemented.
```

### TABLE 3. Block type and source block: read_document from the FEU

`read_document` `{"start": "S1", "chars": 700}`

```text
read_document [D1] document-004.md from [S1], part 1; more follow
(in [H1] File system > [H2] Callback API > [H3] `fs.chmod(path, mode, callback)` > [H4] File modes)
[S9] table (part: characters 0-700 of 704, continues) (text/markdown source)
| Constant               | Octal   | Description              |
| ---------------------- | ------- | ------------------------ |
| `fs.constants.S_IRUSR` | `0o400` | read by owner            |
| `fs.constants.S_IWUSR` | `0o200` | write by owner           |
| `fs.constants.S_IXUSR` | `0o100` | execute/search by owner  |
| `fs.constants.S_IRGRP` | `0o40`  | read by group            |
| `fs.constants.S_IWGRP` | `0o20`  | write by group           |
| `fs.constants.S_IXGRP` | `0o10`  | execute/search by group  |
| `fs.constants.S_IROTH` | `0o4`   | read by others           |
| `fs.constants.S_IWOTH` | `0o2`   | write by others          |
| `fs.constants.S_IXOTH` | `0o1`   | execute/search by other
(more: read_document with the same arguments and part 2)
```

### TABLE 4. navigate_document children

`navigate_document` `{"start": "S1", "to": "children"}`

```text
error: S1 is an FEU, a unit of discovery, not a block of the document: navigate_document moves from a document, a section or a block, and did not move. The FEU's first source block:
[S9] table: | Constant | Octal | Description | | ---------------------- | ------- | ------------------------ | | `fs.constants.S_IR…
```

### TABLE 5. navigate_document previous_block

`navigate_document` `{"start": "S1", "to": "previous_block"}`

```text
error: S1 is an FEU, a unit of discovery, not a block of the document: navigate_document moves from a document, a section or a block, and did not move. The FEU's first source block:
[S9] table: | Constant | Octal | Description | | ---------------------- | ------- | ------------------------ | | `fs.constants.S_IR…
```

### TABLE 6. navigate_document next_block

`navigate_document` `{"start": "S1", "to": "next_block"}`

```text
error: S1 is an FEU, a unit of discovery, not a block of the document: navigate_document moves from a document, a section or a block, and did not move. The FEU's first source block:
[S9] table: | Constant | Octal | Description | | ---------------------- | ------- | ------------------------ | | `fs.constants.S_IR…
```

### TABLE 7. navigate_document previous_sibling

`navigate_document` `{"start": "S1", "to": "previous_sibling"}`

```text
error: S1 is an FEU, a unit of discovery, not a block of the document: navigate_document moves from a document, a section or a block, and did not move. The FEU's first source block:
[S9] table: | Constant | Octal | Description | | ---------------------- | ------- | ------------------------ | | `fs.constants.S_IR…
```

### TABLE 8. navigate_document next_sibling

`navigate_document` `{"start": "S1", "to": "next_sibling"}`

```text
error: S1 is an FEU, a unit of discovery, not a block of the document: navigate_document moves from a document, a section or a block, and did not move. The FEU's first source block:
[S9] table: | Constant | Octal | Description | | ---------------------- | ------- | ------------------------ | | `fs.constants.S_IR…
```

### TABLE 9. navigate_document parent

`navigate_document` `{"start": "S1", "to": "parent"}`

```text
error: S1 is an FEU, a unit of discovery, not a block of the document: navigate_document moves from a document, a section or a block, and did not move. The FEU's first source block:
[S9] table: | Constant | Octal | Description | | ---------------------- | ------- | ------------------------ | | `fs.constants.S_IR…
```

### TABLE 10. read_section from the FEU

`read_section` `{"section": "S1", "chars": 1500}`

```text
read_section [H4] File modes ([D1] document-004.md), the section of [S1], part 1; more follow
[H4] File modes
  [S8] body
The `mode` argument used in both the `fs.chmod()` and `fs.chmodSync()`
methods is a numeric bitmask created using a logical OR of the following
constants:
  [S9] table (text/markdown source)
| Constant               | Octal   | Description              |
| ---------------------- | ------- | ------------------------ |
| `fs.constants.S_IRUSR` | `0o400` | read by owner            |
| `fs.constants.S_IWUSR` | `0o200` | write by owner           |
| `fs.constants.S_IXUSR` | `0o100` | execute/search by owner  |
| `fs.constants.S_IRGRP` | `0o40`  | read by group            |
| `fs.constants.S_IWGRP` | `0o20`  | write by group           |
| `fs.constants.S_IXGRP` | `0o10`  | execute/search by group  |
| `fs.constants.S_IROTH` | `0o4`   | read by others           |
| `fs.constants.S_IWOTH` | `0o2`   | write by others          |
| `fs.constants.S_IXOTH` | `0o1`   | execute/search by others |

  [S10] body
An easier method of constructing the `mode` is to use a sequence of three
octal digits (e.g. `765`). The left-most digit (`7` in the example), specifies
the permissions for the file owner. The middle digit (`6` in the example),
specifies permissions for the group. The right-most digit (`5` in the example),
specifies the permissions for others.
(more: read_section with the same arguments and part 2)
```

### TABLE 11. The FEU again: list_feus over its section

`list_feus` `{"scope": "H4", "limit": 6}`

```text
list_feus [H4] File modes: 5 FEU(s) in all; part 1: 5 returned (1-5), 0 not returned before in this turn; no more

[S11] [D1] document-004.md > [H1] File system > [H2] Callback API > [H3] `fs.chmod(path, mode, callback)` > [H4] File modes · Text
File modes

The `mode` argument used in both the `fs.chmod()` and `fs.chmodSync()`
methods is a numeric bitmask created using a logical OR of the following
constants:

[S1] [D1] document-004.md > [H1] File system > [H2] Callback API > [H3] `fs.chmod(path, mode, callback)` > [H4] File modes · Table
| Constant               | Octal   | Description              |
| ---------------------- | ------- | ------------------------ |
| `fs.constants.S_IRUSR` | `0o400` | read by owner            |
| `fs.constants.S_IWUSR` | `0o200` | write by owner           |
| `fs.constants.S_IXUSR` | `0o100` | execute/search by owner  |
| `fs.constants.S_IRGRP` | `0o40`  | read by group            |
| `fs.constants.S_IWGRP` | `0o20`  | write by group           |
| `fs.constants.S_IXGRP` | `0o10`  | execute/search by group  |
| `fs.constants.S_IROTH` | `0o4`   | read by others           |
| `fs.constants.S_IWOTH` | `0o2`   | write by others          |
| `fs.constants.S_IXOTH` | `0o1`   | execute/search by others |

[S3] [D1] document-004.md > [H1] File system > [H2] Callback API > [H3] `fs.chmod(path, mode, callback)` > [H4] File modes · Text
An easier method of constructing the `mode` is to use a sequence of three
octal digits (e.g. `765`). The left-most digit (`7` in the example), specifies
the permissions for the file owner. The middle digit (`6` in the example),
specifies permissions for the group. The right-most digit (`5` in the example),
specifies the permissions for others.

[S12] [D1] document-004.md > [H1] File system > [H2] Callback API > [H3] `fs.chmod(path, mode, callback)` > [H4] File modes · Table
| Number | Description              |
| ------ | ------------------------ |
| `7`    | read, write, and execute |
| `6`    | read and write           |
| `5`    | read and execute         |
| `4`    | read only                |
| `3`    | write and execute        |
| `2`    | write only               |
| `1`    | execute only             |
| `0`    | no permission            |

[S2] [D1] document-004.md > [H1] File system > [H2] Callback API > [H3] `fs.chmod(path, mode, callback)` > [H4] File modes · Text
For example, the octal value `0o765` means:

* The owner may read, write, and execute the file.
* The group may read and write the file.
* Others may read and execute the file.

When using raw numbers where file modes are expected, any value larger than
`0o777` may result in platform-specific behaviors that are not supported to work
consistently. Therefore constants like `S_ISVTX`, `S_ISGID`, or `S_ISUID` are
not exposed in `fs.constants`.

Caveats: on Windows only the write permission can be changed, and the
distinction among the permissions of group, owner, or others is not
implemented.
```

### 12. The document: read_document_info

`read_document_info` `{"document": "D1"}`

```text
read_document_info [D1] document-004.md
file type md; source file; added 2026-12-15
no source pages; 1480 block(s): 325 section, 1017 body, 4 table, 134 code
404 FEU(s) of up to 512 tokens: 400 Text, 4 Table
lexical search: available; semantic search: available
collections: All docs
```
