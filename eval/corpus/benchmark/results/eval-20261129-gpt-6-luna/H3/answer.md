| Code | Semantics | What happens to the request method on redirect |
|---|---|---|
| **301 Moved Permanently** | The resource has a new permanent URI; future references ought to use it. | A user agent historically changes **POST to GET**. If that is not wanted, use 308. [S5] |
| **302 Found** | The resource is temporarily at a different URI; clients ought to keep using the original URI for future requests. | A user agent historically changes **POST to GET**. If that is not wanted, use 307. [S3] |
| **303 See Other** | Directs the user agent to a different resource that provides an indirect response to the original request—commonly used after POST to point to a separately identifiable result. | The follow-up is a retrieval request: **GET or HEAD**. The new URI is not considered equivalent to the original target. [S4] |
| **307 Temporary Redirect** | The resource is temporarily at a different URI; clients ought to keep using the original URI for future requests. | The user agent **must not change the request method** when automatically redirecting. [S2] |
| **308 Permanent Redirect** | The resource has a new permanent URI; future references ought to use it. | The user agent **must not change the request method** when automatically redirecting. [S9] |

**In short:** 301/308 are permanent, while 302/307 are temporary. The paired codes differ in method handling: **301/302 permit the historical POST-to-GET behavior; 307/308 preserve the method**. **303 is different in purpose:** it explicitly sends the user agent to retrieve another resource, typically with GET or HEAD. [S1, S2, S3, S4, S5, S9]

Sources
  [S5] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 15. Status Codes > 15.4. Redirection 3xx > 15.4.2. 301 Moved Permanently · p.134
  [S3] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 15. Status Codes > 15.4. Redirection 3xx > 15.4.3. 302 Found · p.135
  [S4] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 15. Status Codes > 15.4. Redirection 3xx > 15.4.4. 303 See Other · p.135
  [S2] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 15. Status Codes > 15.4. Redirection 3xx > 15.4.8. 307 Temporary Redirect · p.136
  [S9] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 15. Status Codes > 15.4. Redirection 3xx > 15.4.9. 308 Permanent Redirect · p.136-137
  [S1] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 15. Status Codes > 15.4. Redirection 3xx · p.132-133

Citations: valid

Session dsgba4rc7zgl7pzpl791f  (follow up: yada ask -s dsgba4rc7zgl7pzpl791f "...")
