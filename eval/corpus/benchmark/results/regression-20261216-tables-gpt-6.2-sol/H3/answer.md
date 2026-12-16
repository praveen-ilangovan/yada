In RFC 9110, **301 and 308 are permanent**, **302 and 307 are temporary**, and **303 points to a different resource that provides an indirect answer**. The method rule is separate: **301 and 302 allow `POST` to become `GET`; 307 and 308 preserve the method; 303 calls for a retrieval request (`GET` or `HEAD`) if followed.** [S2, S4, S6, S61]

| Status | What it means | Method on follow-up |
|---|---|---|
| **301 Moved Permanently** | The resource has a new permanent URI. Future references should use the new URI. | The client **may** change `POST` to `GET`; the change is not required. [S49, S51, S54] |
| **302 Found** | The resource is temporarily at another URI. Future requests should still use the original URI. | The client **may** change `POST` to `GET`; the change is not required. [S56, S58, S60] |
| **303 See Other** | `Location` identifies a **different resource** that provides an indirect answer, not a replacement URI for the original resource. | If followed, the client makes a **`GET` or `HEAD`** retrieval request rather than replaying the original operation. This applies regardless of the original method. [S61, S62] |
| **307 Temporary Redirect** | The resource is temporarily at another URI. Future requests should still use the original URI. | The client **must not change the method** when automatically following the redirect. [S80, S82] |
| **308 Permanent Redirect** | The resource has a new permanent URI. Future references should use the new URI. | The client **must not change the method** when automatically following the redirect. [S6, S51, S84, S85] |

Sources
  [S2] rfc9110-http-semantics.pdf > 15.4. Redirection 3xx · p.132
  [S4] rfc9110-http-semantics.pdf > 15.4. Redirection 3xx · p.132
  [S6] rfc9110-http-semantics.pdf > 15.4. Redirection 3xx · p.132
  [S61] rfc9110-http-semantics.pdf > 15.4.4. 303 See Other · p.135
  [S49] rfc9110-http-semantics.pdf > 15.4.2. 301 Moved Permanently · p.134
  [S51] rfc9110-http-semantics.pdf > 15.4.2. 301 Moved Permanently · p.134
  [S54] rfc9110-http-semantics.pdf > 15.4.2. 301 Moved Permanently · p.134
  [S56] rfc9110-http-semantics.pdf > 15.4.3. 302 Found · p.135
  [S58] rfc9110-http-semantics.pdf > 15.4.3. 302 Found · p.135
  [S60] rfc9110-http-semantics.pdf > 15.4.3. 302 Found · p.135
  [S62] rfc9110-http-semantics.pdf > 15.4.4. 303 See Other · p.135
  [S80] rfc9110-http-semantics.pdf > 15.4.8. 307 Temporary Redirect · p.136
  [S82] rfc9110-http-semantics.pdf > 15.4.8. 307 Temporary Redirect · p.136
  [S84] rfc9110-http-semantics.pdf > 15.4.9. 308 Permanent Redirect · p.136
  [S85] rfc9110-http-semantics.pdf > 15.4.9. 308 Permanent Redirect · p.137

Citations: valid

Session q36x3154xwnizmh8p9ksu  (follow up: yada ask -s q36x3154xwnizmh8p9ksu "...")
