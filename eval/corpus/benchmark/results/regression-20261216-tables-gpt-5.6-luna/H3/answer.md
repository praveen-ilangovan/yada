All five are **3xx redirections**, but they differ along two axes:

1. **Whether the resource’s URI has changed permanently or temporarily**
2. **Whether the redirected request may change method**

| Code | Semantics | Treatment of request method |
|---|---|---|
| **301 Moved Permanently** | The target resource has a **new permanent URI**. Future references should use the new URI, normally supplied in `Location`. [S68, S69] | A user agent **may change `POST` to `GET`** when following the redirect. This is historical behavior; if method preservation is required, use **308**. [S70] |
| **302 Found** | The target resource is **temporarily** at another URI. Clients should continue using the original URI for future requests because the redirection may change. [S75, S76] | A user agent **may change `POST` to `GET`** when following it. If that is undesirable, use **307**. [S77] |
| **303 See Other** | Redirects to a **different resource** that provides an indirect response to the original request. The new URI is **not equivalent** to the original target. It is especially useful after `POST`, so the result can be retrieved as a separately identifiable, bookmarkable, and cacheable resource. [S80, S81] | Specifically permits a follow-up **retrieval request—`GET` or `HEAD`**—regardless of the original method. Thus it is the redirect intended to change the operation into retrieval rather than repeat the original method. [S80, S81] |
| **307 Temporary Redirect** | The target resource is temporarily at another URI; future requests should continue using the original URI. [S99] | **Must preserve the request method** when automatically redirecting. It is the method-preserving counterpart to 302. [S25, S99, S101] |
| **308 Permanent Redirect** | The target resource has a **new permanent URI**, and future references should use it. It is the permanent counterpart to 301. [S103, S104] | **Must preserve the request method** when automatically redirecting. It is the method-preserving counterpart to 301. [S25, S103] |

### Practical summary

- **301 vs. 308:** permanent move; **301 may turn POST into GET**, while **308 preserves the method**.
- **302 vs. 307:** temporary move; **302 may turn POST into GET**, while **307 preserves the method**.
- **303:** deliberately points to another resource and allows retrieval with **GET/HEAD**, commonly implementing the “POST, then retrieve the result” pattern. [S80, S81]
- The RFC explains that 307 and 308 were added to make method preservation unambiguous, after historical user-agent behavior for 301 and 302 converged on changing `POST` to `GET`. [S25]

Sources
  [S68] rfc9110-http-semantics.pdf > 15.4.2. 301 Moved Permanently · p.134
  [S69] rfc9110-http-semantics.pdf > 15.4.2. 301 Moved Permanently · p.134
  [S70] rfc9110-http-semantics.pdf > 15.4.2. 301 Moved Permanently · p.134
  [S75] rfc9110-http-semantics.pdf > 15.4.3. 302 Found · p.135
  [S76] rfc9110-http-semantics.pdf > 15.4.3. 302 Found · p.135
  [S77] rfc9110-http-semantics.pdf > 15.4.3. 302 Found · p.135
  [S80] rfc9110-http-semantics.pdf > 15.4.4. 303 See Other · p.135
  [S81] rfc9110-http-semantics.pdf > 15.4.4. 303 See Other · p.135
  [S99] rfc9110-http-semantics.pdf > 15.4.8. 307 Temporary Redirect · p.136
  [S25] rfc9110-http-semantics.pdf > 15.4. Redirection 3xx · p.132
  [S101] rfc9110-http-semantics.pdf > 15.4.8. 307 Temporary Redirect · p.136
  [S103] rfc9110-http-semantics.pdf > 15.4.9. 308 Permanent Redirect · p.136
  [S104] rfc9110-http-semantics.pdf > 15.4.9. 308 Permanent Redirect · p.137

Citations: valid

Session tpbkmsn2foxhadyxa3htd  (follow up: yada ask -s tpbkmsn2foxhadyxa3htd "...")
