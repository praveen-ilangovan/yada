Based on the provided documentation, the comparison of HTTP status codes 301, 302, 303, 307, and 308 is as follows:

### Semantics and Purpose
*   **301 Moved Permanently**: Indicates that the target resource has been assigned a new **permanent** URI. Future references to the resource should use the new URI [S118].
*   **302 Found**: Indicates that the target resource resides **temporarily** under a different URI. Clients should continue to use the original target URI for future requests [S125].
*   **303 See Other**: Indicates that the server is redirecting the user agent to a **different resource** (not necessarily an equivalent one) to provide an indirect response to the original request [S130]. It is often used to redirect the output of a POST action to a separate resource that can be bookmarked and cached [S131].
*   **307 Temporary Redirect**: Indicates that the target resource resides **temporarily** under a different URI. Like 302, the client should continue using the original URI for future requests [S149].
*   **308 Permanent Redirect**: Indicates that the target resource has been assigned a new **permanent** URI, and any future references should use the new URI [S153].

### Treatment of Request Method Change
The primary distinction between these codes (particularly 301/302 vs. 307/308) is whether the request method is preserved during automatic redirection:

| Status Code | Method Treatment | Detail |
| :--- | :--- | :--- |
| **301 Moved Permanently** | **May Change** | For historical reasons, user agents may change the request method from **POST to GET** for the subsequent request [S120]. |
| **302 Found** | **May Change** | For historical reasons, user agents may change the request method from **POST to GET** for the subsequent request [S127]. |
| **303 See Other** | **Changes to GET/HEAD** | The user agent is expected to perform a retrieval request (**GET or HEAD**) targeting the new URI, regardless of the original method [S130]. |
| **307 Temporary Redirect**| **Preserved** | Explicitly designed as a **method-preserving** redirect; the user agent must not change the request method [S75, S149]. |
| **308 Permanent Redirect**| **Preserved** | Explicitly designed as a **method-preserving** redirect; it serves as the permanent counterpart to 307 and avoids the historical POST $\rightarrow$ GET change seen in 301 [S75]. |

Sources
  [S118] rfc9110-http-semantics.pdf > 15.4.2. 301 Moved Permanently · p.134
  [S125] rfc9110-http-semantics.pdf > 15.4.3. 302 Found · p.135
  [S130] rfc9110-http-semantics.pdf > 15.4.4. 303 See Other · p.135
  [S131] rfc9110-http-semantics.pdf > 15.4.4. 303 See Other · p.135
  [S149] rfc9110-http-semantics.pdf > 15.4.8. 307 Temporary Redirect · p.136
  [S153] rfc9110-http-semantics.pdf > 15.4.9. 308 Permanent Redirect · p.136
  [S120] rfc9110-http-semantics.pdf > 15.4.2. 301 Moved Permanently · p.134
  [S127] rfc9110-http-semantics.pdf > 15.4.3. 302 Found · p.135
  [S75] rfc9110-http-semantics.pdf > 15.4. Redirection 3xx · p.132

Citations: valid

Session 18qzelmybv98g8un9oa4u  (follow up: yada ask -s 18qzelmybv98g8un9oa4u "...")
