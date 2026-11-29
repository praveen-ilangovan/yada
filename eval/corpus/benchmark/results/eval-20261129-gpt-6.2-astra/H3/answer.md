| HTTP status | What `Location` means | Method if the client follows the redirect |
|---|---|---|
| **301 Moved Permanently** | The resource has a new permanent URI. Future references should use it. | The client **may, but need not, change `POST` to `GET`**. This is a historical exception, not general permission to change methods. [S3, S10] |
| **302 Found** | The resource is temporarily at another URI. Future requests should still use the original URI. | As with 301, the client **may, but need not, change `POST` to `GET`**. [S1, S10] |
| **303 See Other** | The URI identifies a **different resource** that provides an indirect answer to the original request, not a new address for the original resource. | The follow-up is a **retrieval (`GET` or `HEAD`)**. For example, after a `POST`, the client can `GET` the result rather than repeat the `POST`. [S13] |
| **307 Temporary Redirect** | Temporary, as with 302: future requests should still use the original URI. | An automatically redirecting client **must not change the method**: `POST` stays `POST`. [S7] |
| **308 Permanent Redirect** | Permanent, as with 301: future references should use the new URI. | The redirect **preserves the method**: `POST` stays `POST`. [S8, S10] |

Sources
  [S3] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 15. Status Codes > 15.4. Redirection 3xx > 15.4.2. 301 Moved Permanently · p.134
  [S10] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 15. Status Codes > 15.4. Redirection 3xx · p.132-133
  [S1] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 15. Status Codes > 15.4. Redirection 3xx > 15.4.3. 302 Found · p.135
  [S13] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 15. Status Codes > 15.4. Redirection 3xx > 15.4.4. 303 See Other · p.135
  [S7] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 15. Status Codes > 15.4. Redirection 3xx > 15.4.8. 307 Temporary Redirect · p.136
  [S8] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 15. Status Codes > 15.4. Redirection 3xx > 15.4.9. 308 Permanent Redirect · p.136-137

Citations: valid

Session a8gljq6e7nwf8c0z5elap  (follow up: yada ask -s a8gljq6e7nwf8c0z5elap "...")
