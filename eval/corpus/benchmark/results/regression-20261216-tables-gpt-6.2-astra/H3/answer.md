| HTTP status | What it means | Method if the client follows the redirect |
|---|---|---|
| **301 Moved Permanently** | The resource has a new permanent URI. Future references should use the new URI. | The client **may, but need not, change `POST` to `GET`** for historical compatibility. [S49, S51, S54] |
| **302 Found** | The resource is temporarily at another URI. Future requests should still use the original URI. | As with 301, the client **may, but need not, change `POST` to `GET`**. [S56, S58, S60] |
| **303 See Other** | `Location` identifies a **different resource** that provides an indirect answer to the original request, not a replacement URI for the original resource. | The follow-up is a **retrieval** (`GET` or `HEAD`). For example, after a `POST`, the client can retrieve the result rather than repeat the `POST`. [S61, S62] |
| **307 Temporary Redirect** | Temporary, like 302: future requests should still use the original URI. | On automatic redirection, the client **must not change the method**: `POST` stays `POST`. [S80, S82] |
| **308 Permanent Redirect** | Permanent, like 301: future references should use the new URI. | The redirect **preserves the method**: `POST` stays `POST`. [S6, S84] |

Sources
  [S49] rfc9110-http-semantics.pdf > 15.4.2. 301 Moved Permanently · p.134
  [S51] rfc9110-http-semantics.pdf > 15.4.2. 301 Moved Permanently · p.134
  [S54] rfc9110-http-semantics.pdf > 15.4.2. 301 Moved Permanently · p.134
  [S56] rfc9110-http-semantics.pdf > 15.4.3. 302 Found · p.135
  [S58] rfc9110-http-semantics.pdf > 15.4.3. 302 Found · p.135
  [S60] rfc9110-http-semantics.pdf > 15.4.3. 302 Found · p.135
  [S61] rfc9110-http-semantics.pdf > 15.4.4. 303 See Other · p.135
  [S62] rfc9110-http-semantics.pdf > 15.4.4. 303 See Other · p.135
  [S80] rfc9110-http-semantics.pdf > 15.4.8. 307 Temporary Redirect · p.136
  [S82] rfc9110-http-semantics.pdf > 15.4.8. 307 Temporary Redirect · p.136
  [S6] rfc9110-http-semantics.pdf > 15.4. Redirection 3xx · p.132
  [S84] rfc9110-http-semantics.pdf > 15.4.9. 308 Permanent Redirect · p.136

Citations: valid

Session pnm1wljuzumrby1cb6dyc  (follow up: yada ask -s pnm1wljuzumrby1cb6dyc "...")
