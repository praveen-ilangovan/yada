I have all five status codes from RFC 9110 (Section 15.4, Redirection 3xx). Here is the comparison.

## Semantics

**301 Moved Permanently** [S1–S4]: The target resource has been assigned a *new permanent URI* and future references ought to use it. The server *suggests* a UA with link‑editing capability may permanently replace the old reference (in practice usually ignored unless the UA is authoring content, the connection is secured, and the server is a trusted authority). Heuristically cacheable.

**302 Found** [S8–S9]: The resource resides *temporarily* under a different URI; because the redirection might change, the client ought to keep using the original target URI for future requests. Not described as cacheable.

**303 See Other** [S13–S16]: The server redirects the UA to a *different resource* (in `Location`) meant to provide an *indirect response* to the original request. The UA performs a retrieval request (GET or HEAD over HTTP) and presents the eventual result as the answer. Critically, the new URI is **not** considered equivalent to the target URI. Primarily used so a POST action's output can be redirected to a separately identifiable, bookmarkable, cacheable resource. A 303 to a GET means the server has no transferable representation but offers a descriptive resource.

**307 Temporary Redirect** [S17–S18]: The resource resides *temporarily* under a different URI and the client ought to keep using the original URI — semantically like 302, but it is the method‑preserving variant.

**308 Permanent Redirect** [S21–S25]: The resource has been assigned a *new permanent URI* and future references ought to use it — semantically like 301, but the method‑preserving variant. Heuristically cacheable. Note it is much younger (June 2014) than its siblings and may not be recognized everywhere.

**Pattern:** 301/308 are the "permanent" pair; 302/307 the "temporary" pair; 303 is the "different resource" case.

## How each treats a change of request method

| Code | Method behavior |
|------|-----------------|
| **301** | For historical reasons, a UA **changes the method from POST to GET** on the subsequent request. To avoid this, use 308 instead [S3]. |
| **302** | Same historical behavior: UA **changes POST to GET** on the subsequent request. To avoid this, use 307 instead [S10]. |
| **303** | **Always** changes the follow‑up to a retrieval request — a **GET or HEAD** — regardless of the original method, because it points to a *different* (non‑equivalent) resource [S13, S14]. |
| **307** | **MUST NOT change the request method** — the automatic redirect preserves the method (e.g., a POST stays a POST) [S17, S19]. |
| **308** | The method‑preserving permanent counterpart of 301: the redirect is intended to **preserve the method** (301's note directs you to 308 specifically to avoid the POST→GET change) [S3, S21–S24]. |

**Summary of the method distinction:**
- **301 and 302** — legacy codes where browsers/UA historically flip POST→GET; the resource is still treated as *the same* resource at a different URI.
- **307 and 308** — added precisely to fix that: they require the method and body to be preserved (307 temporary, 308 permanent).
- **303** — intentionally *changes* the method to GET/HEAD, and to a *different* resource (not a mere URI alias of the original).

All five use a `Location` header field for the automatic redirection [S2, S9, S13, S18, S23].

[Source: RFC 9110 — HTTP Semantics, Section 15.4 Redirection 3xx, D2, pp. 134–137]

Sources
  [S1] rfc9110-http-semantics.pdf > 15.4.2. 301 Moved Permanently · p.134
  [S2] rfc9110-http-semantics.pdf > 15.4.2. 301 Moved Permanently · p.134
  [S3] rfc9110-http-semantics.pdf > 15.4.2. 301 Moved Permanently · p.134
  [S4] rfc9110-http-semantics.pdf > 15.4.2. 301 Moved Permanently · p.134
  [S8] rfc9110-http-semantics.pdf > 15.4.3. 302 Found · p.135
  [S9] rfc9110-http-semantics.pdf > 15.4.3. 302 Found · p.135
  [S13] rfc9110-http-semantics.pdf > 15.4.4. 303 See Other · p.135
  [S14] rfc9110-http-semantics.pdf > 15.4.4. 303 See Other · p.135
  [S15] rfc9110-http-semantics.pdf > 15.4.4. 303 See Other · p.135
  [S16] rfc9110-http-semantics.pdf > 15.4.4. 303 See Other · p.135
  [S17] rfc9110-http-semantics.pdf > 15.4.8. 307 Temporary Redirect · p.136
  [S18] rfc9110-http-semantics.pdf > 15.4.8. 307 Temporary Redirect · p.136
  [S21] rfc9110-http-semantics.pdf > 15.4.9. 308 Permanent Redirect · p.136
  [S22] rfc9110-http-semantics.pdf > 15.4.9. 308 Permanent Redirect · p.137
  [S23] rfc9110-http-semantics.pdf > 15.4.9. 308 Permanent Redirect · p.137
  [S24] rfc9110-http-semantics.pdf > 15.4.9. 308 Permanent Redirect · p.137
  [S25] rfc9110-http-semantics.pdf > 15.4.9. 308 Permanent Redirect · p.137
  [S10] rfc9110-http-semantics.pdf > 15.4.3. 302 Found · p.135
  [S19] rfc9110-http-semantics.pdf > 15.4.8. 307 Temporary Redirect · p.136

Citations: valid

Session xmtoirh3ksrf7ti0bg1yr  (follow up: yada ask -s xmtoirh3ksrf7ti0bg1yr "...")
