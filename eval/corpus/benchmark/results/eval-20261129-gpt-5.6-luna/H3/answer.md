All five are **3xx redirection responses**, normally using `Location`; they differ along two axes: whether the original URI has changed **permanently or temporarily**, and whether the redirected request preserves the original method.

| Status | Semantics | Treatment of request method |
|---|---|---|
| **301 Moved Permanently** | The target resource has a new permanent URI. Future references should use the new URI, and clients may update stored links accordingly. [S69, S70] | A user agent **may change `POST` to `GET`** when following the redirect. If preserving the method is important, use **308**. [S71] |
| **302 Found** | The target resource is temporarily available at a different URI; clients should continue using the original URI for future requests because the redirection may change. [S76, S77] | Historically, a user agent **may change `POST` to `GET`**. If that is not wanted, use **307**. [S78] |
| **303 See Other** | Redirects to a **different resource** that provides an indirect response to the original request. The `Location` URI is not considered equivalent to the original target. It is especially useful after `POST`, so the result can be separately identified, bookmarked, and cached. [S81, S82] | The follow-up is a **retrieval request—`GET` or `HEAD`—rather than the original method**. This applies regardless of the original request method. [S81, S82] |
| **307 Temporary Redirect** | The target resource is temporarily at another URI; future requests should continue using the original URI. [S100, S101] | **Must not change the request method** when automatically following the redirect. Thus, for example, `POST` remains `POST`, including its request semantics. [S100, S102] |
| **308 Permanent Redirect** | The target resource has a new permanent URI, with the same general permanence semantics as 301. [S104–S106] | **Preserves the original request method**. 308 was introduced, together with 307, to unambiguously specify method-preserving redirects; it is the permanent counterpart to 307. [S26, S71] |

### Practical rule

- Use **301/302** for the conventional redirect behavior where a `POST` may become `GET`.
- Use **303** when the intended result is explicitly a retrieval of another resource.
- Use **307/308** when the method—and therefore the operation, request body, and method-specific semantics—must be retained.
- Choose between the pairs by duration: **302/307 = temporary**, **301/308 = permanent**.

When a client follows any redirect, it replaces the target URI with the `Location` URI and then changes the method according to the status code’s semantics. [S33–S43]

Sources
  [S69] rfc9110-http-semantics.pdf > 15.4.2. 301 Moved Permanently · p.134
  [S70] rfc9110-http-semantics.pdf > 15.4.2. 301 Moved Permanently · p.134
  [S71] rfc9110-http-semantics.pdf > 15.4.2. 301 Moved Permanently · p.134
  [S76] rfc9110-http-semantics.pdf > 15.4.3. 302 Found · p.135
  [S77] rfc9110-http-semantics.pdf > 15.4.3. 302 Found · p.135
  [S78] rfc9110-http-semantics.pdf > 15.4.3. 302 Found · p.135
  [S81] rfc9110-http-semantics.pdf > 15.4.4. 303 See Other · p.135
  [S82] rfc9110-http-semantics.pdf > 15.4.4. 303 See Other · p.135
  [S100] rfc9110-http-semantics.pdf > 15.4.8. 307 Temporary Redirect · p.136
  [S101] rfc9110-http-semantics.pdf > 15.4.8. 307 Temporary Redirect · p.136
  [S102] rfc9110-http-semantics.pdf > 15.4.8. 307 Temporary Redirect · p.136
  [S26] rfc9110-http-semantics.pdf > 15.4. Redirection 3xx · p.132

Citations: valid

Session kvijnabfrzbm994vmppbc  (follow up: yada ask -s kvijnabfrzbm994vmppbc "...")
