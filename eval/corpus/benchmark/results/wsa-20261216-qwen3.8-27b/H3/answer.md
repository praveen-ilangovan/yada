Below is the comparison based on RFC 9110’s status-code definitions.

| Code | Core semantic meaning | Relationship of `Location` URI to the original target | Request-method treatment |
|---|---|---:|---|
| **301 Moved Permanently** | The target resource has a **new permanent URI**, and future references should use the new URI. The server may suggest that link-editing clients replace the old URI with the new one. It is heuristically cacheable. [S59, S62] | Treated as the **same resource under a new URI**. [S12] | Historically, a client **may change POST to GET** when following the redirect; if method preservation is required, use **308** instead. [S61, S16] |
| **302 Found** | The target resource resides **temporarily** under a different URI, so clients should generally continue using the original URI for future requests. [S66] | Treated as the **same resource temporarily elsewhere**. [S12] | Historically, a client **may change POST to GET** when following the redirect; if method preservation is required, use **307** instead. [S68, S16] |
| **303 See Other** | The server redirects the client to a **different resource** whose response is intended as an **indirect response** to the original request. It is especially useful after a POST, where the result can be represented by a separately identifiable, bookmarkable, cacheable resource. [S71, S72] | The `Location` URI is **not considered equivalent** to the original target URI. [S71] | The follow-up is a **retrieval request**—in HTTP, a **GET or HEAD** request—so the original method is not preserved. [S71, S16, S32] |
| **307 Temporary Redirect** | The target resource resides **temporarily** under a different URI, and clients should continue using the original URI for future requests. [S95] | Treated as the **same resource temporarily elsewhere**. [S12] | A client **MUST NOT** change the request method when automatically following the redirect. [S95, S97, S16] |
| **308 Permanent Redirect** | The target resource has a **new permanent URI**, and future references should use the new URI. Like 301, it suggests permanent replacement of references and is heuristically cacheable. [S99, S102] | Treated as the **same resource under a new URI**. [S12] | It is explicitly **method-preserving**; it was introduced to unambiguously indicate a permanent redirect that does not change the method. [S16, S90, S61] |

In short:

- **301 and 308** are both **permanent** moves of the same resource.  
  The difference is that **301 has legacy behavior allowing POST to become GET**, whereas **308 preserves the method** unambiguously. [S61, S16, S90]

- **302 and 307** are both **temporary** moves of the same resource.  
  The difference is that **302 has legacy behavior allowing POST to become GET**, whereas **307 must preserve the method**. [S68, S16, S95, S97]

- **303 is different in kind**: it points to a **different resource** intended to provide an indirect response, and the follow-up request is made as a **GET or HEAD** retrieval rather than with the original method. [S71, S72, S16]

Sources
  [S59] rfc9110-http-semantics.pdf > 15.4.2. 301 Moved Permanently · p.134
  [S62] rfc9110-http-semantics.pdf > 15.4.2. 301 Moved Permanently · p.134
  [S12] rfc9110-http-semantics.pdf > 15.4. Redirection 3xx · p.132
  [S61] rfc9110-http-semantics.pdf > 15.4.2. 301 Moved Permanently · p.134
  [S16] rfc9110-http-semantics.pdf > 15.4. Redirection 3xx · p.132
  [S66] rfc9110-http-semantics.pdf > 15.4.3. 302 Found · p.135
  [S68] rfc9110-http-semantics.pdf > 15.4.3. 302 Found · p.135
  [S71] rfc9110-http-semantics.pdf > 15.4.4. 303 See Other · p.135
  [S72] rfc9110-http-semantics.pdf > 15.4.4. 303 See Other · p.135
  [S32] rfc9110-http-semantics.pdf > 15.4. Redirection 3xx · p.133
  [S95] rfc9110-http-semantics.pdf > 15.4.8. 307 Temporary Redirect · p.136
  [S97] rfc9110-http-semantics.pdf > 15.4.8. 307 Temporary Redirect · p.136
  [S99] rfc9110-http-semantics.pdf > 15.4.9. 308 Permanent Redirect · p.136
  [S102] rfc9110-http-semantics.pdf > 15.4.9. 308 Permanent Redirect · p.137
  [S90] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 15. Status Codes > 15.4. Redirection 3xx > 15.4.9. 308 Permanent Redirect · p.136-137

Citations: valid

Session xg3rhemgqbgrtcu6rkk45  (follow up: yada ask -s xg3rhemgqbgrtcu6rkk45 "...")
