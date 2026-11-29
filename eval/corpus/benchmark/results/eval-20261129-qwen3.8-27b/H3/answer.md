I now have all the evidence needed from RFC 9110 (HTTP Semantics), section 15.4 of the collection. The other two documents are unrelated. Here is the comparison:

---

## Comparison of 301, 302, 303, 307, and 308

All five are 3xx Redirection codes, but they fall into two functional groups, with 303 as a distinct third category.

### Group 1 — Same-resource redirects (URI substitution)

**301 Moved Permanently** [S26]
- **Duration:** Permanent. The resource "has been assigned a new permanent URI and any future references to this resource ought to use one of the enclosed URIs." The server suggests user agents with link-editing capability can permanently replace references.
- **Cacheability:** Heuristically cacheable.
- **Method handling:** For historical reasons, user agents **change the request method from POST to GET** on the redirected request. If this is undesired, the spec directs the use of 308 instead. [S28]

**302 Found** [S33]
- **Duration:** Temporary. The resource "resides temporarily under a different URI." The client ought to continue using the original target URI for future requests.
- **Cacheability:** Not stated as heuristically cacheable (unlike 301/308).
- **Method handling:** For historical reasons, user agents **change the request method from POST to GET** on the redirected request. If this is undesired, the spec directs the use of 307 instead. [S35]

**307 Temporary Redirect** [S14]
- **Duration:** Temporary. Same semantics as 302 — the resource "resides temporarily under a different URI," and the client ought to continue using the original URI for future requests.
- **Cacheability:** Not stated as heuristically cacheable.
- **Method handling:** The user agent **MUST NOT change the request method** if it performs an automatic redirection. This is the only one of the five with a MUST-level method-preservation requirement. [S14, S16]

**308 Permanent Redirect** [S18, S19]
- **Duration:** Permanent. Semantics parallel 301 — the resource "has been assigned a new permanent URI," with the same link-editing suggestion and trust conditions.
- **Cacheability:** Heuristically cacheable (like 301). [S21]
- **Method handling:** Method-preserving. The history note in §15.4 states that "307 (Temporary Redirect) and 308 (Permanent Redirect) were later added to unambiguously indicate method-preserving redirects." [S3] The 301 note explicitly positions 308 as the alternative when POST→GET conversion is undesired. [S28]
- **Age note:** Younger than its siblings (June 2014) and "might not be recognized everywhere." [S22]

### Group 2 — Different-resource redirect

**303 See Other** [S1]
- **Semantics:** Fundamentally different from the other four. The server is redirecting the user agent to a **different resource** — one that is "not considered equivalent to the target URI" — which provides an **indirect response** to the original request. The user agent performs a **GET or HEAD** retrieval on the new URI and presents the result as the answer.
- **Applicability:** Explicitly applicable to any HTTP method. Primarily used to allow the **output of a POST action** to be redirected to a separately identifiable, bookmarkable, and cacheable resource.
- **Method handling:** The method is **always changed to GET** (or HEAD). This is not a historical accident but the defined behaviour: the user agent "can perform a retrieval request targeting that URI (a GET or HEAD request if using HTTP)."
- **A 303 to a GET** has special meaning: the origin server does not have a transferable representation, but the Location points to a descriptive resource. [S1]

### Summary table

| Code | Duration | Resource identity | Method on redirect | Cacheable |
|------|----------|-------------------|--------------------|-----------|
| **301** | Permanent | Same resource, new URI | POST → GET (historical) | Heuristically |
| **302** | Temporary | Same resource, new URI | POST → GET (historical) | — |
| **303** | (not specified) | **Different** resource (indirect response) | Always → GET/HEAD | — |
| **307** | Temporary | Same resource, new URI | **MUST NOT** change (method preserved) | — |
| **308** | Permanent | Same resource, new URI | Method preserved | Heuristically |

### Historical rationale

The §15.4 introductory note explains the split: in HTTP/1.0, 301 and 302 were originally method-preserving, but early user agents disagreed on whether to keep POST on redirect or switch to GET. Practice converged on POST→GET. **307 and 308 were added later to unambiguously indicate method-preserving redirects**, and 301/302 were redefined to permit (rather than require) the POST→GET change. [S3]

### Sources

All citations are from **RFC 9110 – HTTP Semantics** [D1], section 15.4 (Redirection 3xx), pages 132–137.

Sources
  [S26] rfc9110-http-semantics.pdf > 15.4.2. 301 Moved Permanently · p.134
  [S28] rfc9110-http-semantics.pdf > 15.4.2. 301 Moved Permanently · p.134
  [S33] rfc9110-http-semantics.pdf > 15.4.3. 302 Found · p.135
  [S35] rfc9110-http-semantics.pdf > 15.4.3. 302 Found · p.135
  [S14] rfc9110-http-semantics.pdf > 15.4.8. 307 Temporary Redirect · p.136
  [S16] rfc9110-http-semantics.pdf > 15.4.8. 307 Temporary Redirect · p.136
  [S18] rfc9110-http-semantics.pdf > 15.4.9. 308 Permanent Redirect · p.136
  [S19] rfc9110-http-semantics.pdf > 15.4.9. 308 Permanent Redirect · p.137
  [S21] rfc9110-http-semantics.pdf > 15.4.9. 308 Permanent Redirect · p.137
  [S3] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 15. Status Codes > 15.4. Redirection 3xx · p.132-133
  [S22] rfc9110-http-semantics.pdf > 15.4.9. 308 Permanent Redirect · p.137
  [S1] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 15. Status Codes > 15.4. Redirection 3xx > 15.4.4. 303 See Other · p.135

Citations: valid

Session gw9g6gi8nbubmxwq4b0xu  (follow up: yada ask -s gw9g6gi8nbubmxwq4b0xu "...")
