**301 and 308 are permanent; 302 and 307 are temporary.** The method distinction is that **301 and 302 may turn POST into GET**, while **307 and 308 preserve the method**. **303** instead points to a different resource to retrieve as an indirect answer. [S2, S4, S6]

| Status | What it means | Method on follow-up |
|---|---|---|
| **301 Moved Permanently** | The resource has a new permanent URI. Use it for future references. | The client **may** change `POST` to `GET`; it is not required to. [S49, S51, S54] |
| **302 Found** | The resource is temporarily at another URI. Keep using the original URI for future requests. | The client **may** change `POST` to `GET`; it is not required to. [S56, S58, S60] |
| **303 See Other** | `Location` identifies a different resource that provides an indirect answer, not an equivalent URI for the original resource. | If followed, make a retrieval request (`GET` or `HEAD`) rather than replaying the original action. A `GET` therefore need not change methods. [S61, S62, S63] |
| **307 Temporary Redirect** | Like 302, the move is temporary; keep using the original URI for future requests. | The client **must not** change the method when automatically following the redirect. `POST` stays `POST`. [S80, S82] |
| **308 Permanent Redirect** | Like 301, the resource has a new permanent URI for future references. | The redirect **preserves the method**. `POST` stays `POST`. [S6, S51, S84, S85] |

Sources
  [S2] rfc9110-http-semantics.pdf > 15.4. Redirection 3xx · p.132
  [S4] rfc9110-http-semantics.pdf > 15.4. Redirection 3xx · p.132
  [S6] rfc9110-http-semantics.pdf > 15.4. Redirection 3xx · p.132
  [S49] rfc9110-http-semantics.pdf > 15.4.2. 301 Moved Permanently · p.134
  [S51] rfc9110-http-semantics.pdf > 15.4.2. 301 Moved Permanently · p.134
  [S54] rfc9110-http-semantics.pdf > 15.4.2. 301 Moved Permanently · p.134
  [S56] rfc9110-http-semantics.pdf > 15.4.3. 302 Found · p.135
  [S58] rfc9110-http-semantics.pdf > 15.4.3. 302 Found · p.135
  [S60] rfc9110-http-semantics.pdf > 15.4.3. 302 Found · p.135
  [S61] rfc9110-http-semantics.pdf > 15.4.4. 303 See Other · p.135
  [S62] rfc9110-http-semantics.pdf > 15.4.4. 303 See Other · p.135
  [S63] rfc9110-http-semantics.pdf > 15.4.4. 303 See Other · p.135
  [S80] rfc9110-http-semantics.pdf > 15.4.8. 307 Temporary Redirect · p.136
  [S82] rfc9110-http-semantics.pdf > 15.4.8. 307 Temporary Redirect · p.136
  [S84] rfc9110-http-semantics.pdf > 15.4.9. 308 Permanent Redirect · p.136
  [S85] rfc9110-http-semantics.pdf > 15.4.9. 308 Permanent Redirect · p.137

Citations: valid

Session lkhortluhibly8zp626m9  (follow up: yada ask -s lkhortluhibly8zp626m9 "...")
