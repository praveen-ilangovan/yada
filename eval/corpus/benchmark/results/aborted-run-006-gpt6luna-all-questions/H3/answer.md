All five are 3xx redirections, but they differ in what the destination means and whether an automatic redirect may change the method:

| Code | Semantics | Request-method treatment on automatic redirect |
|---|---|---|
| **301 Moved Permanently** | The resource has a new permanent URI; future references ought to use it. | For historical reasons, a user agent may change **POST to GET**. Use 308 if that change is not wanted. |
| **302 Found** | The resource is temporarily at a different URI; clients ought to keep using the original URI for future requests. | For historical reasons, a user agent may change **POST to GET**. Use 307 if that change is not wanted. |
| **303 See Other** | Directs the user to a different resource at `Location`, as an indirect response to the original request (commonly after POST). | The follow-up is a retrieval request—**GET or HEAD**—rather than continuation of the original method. |
| **307 Temporary Redirect** | The resource is temporarily at a different URI; clients ought to keep using the original URI for future requests. | The user agent **must not change the request method** when automatically redirecting. |
| **308 Permanent Redirect** | The resource has a new permanent URI; future references ought to use it. | No 301-style POST-to-GET exception is specified; 308 is the permanent counterpart used when the method should be preserved. |

In short: 301/302 are permanent/temporary and historically allow POST→GET; 308/307 are their method-preserving counterparts; 303 specifically sends the client to retrieve a separate resource. [S5] [S4] [S7] [S3] [S10]

Findings
  1. 301 is a permanent move, and its historical POST redirect behavior allows the user agent to change POST to GET; 308 is the alternative when that change is undesired. [S5, S10]
  2. 302 is a temporary move, and its historical POST redirect behavior allows the user agent to change POST to GET; 307 is the alternative when that change is undesired. [S4, S3]
  3. 303 redirects to another resource as an indirect response and permits a retrieval request (GET or HEAD), primarily after POST. [S7]
  4. 307 is temporary and explicitly prohibits changing the request method during automatic redirection. [S3]
  5. 308 is permanent and is paired with 301 as the method-preserving alternative. [S10, S5]

Sources
  [S5] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 15. Status Codes > 15.4. Redirection 3xx > 15.4.2. 301 Moved Permanently · p.134
  [S4] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 15. Status Codes > 15.4. Redirection 3xx > 15.4.3. 302 Found · p.135
  [S7] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 15. Status Codes > 15.4. Redirection 3xx > 15.4.4. 303 See Other · p.135
  [S3] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 15. Status Codes > 15.4. Redirection 3xx > 15.4.8. 307 Temporary Redirect · p.136
  [S10] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 15. Status Codes > 15.4. Redirection 3xx > 15.4.9. 308 Permanent Redirect · p.136-137

Session 35a0e6ihbdbi9snwc05cz  (follow up: yada ask -s 35a0e6ihbdbi9snwc05cz "...")
