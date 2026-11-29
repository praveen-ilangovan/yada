The following is a comparison of the HTTP status codes 301, 302, 303, 307, and 308 based on their semantics and their treatment of the request method.

### Semantics and Nature of Redirection

| Status Code | Name | Semantics | Duration | Resource Equivalence |
| :--- | :--- | :--- | :--- | :--- |
| **301** | Moved Permanently | The target resource has been assigned a new permanent URI [S3]. | Permanent | Equivalent |
| **302** | Found | The target resource resides temporarily under a different URI [S10]. | Temporary | Equivalent |
| **303** | See Other | The server redirects the user agent to a different resource to provide an indirect response to the original request [S15]. | N/A | Not Equivalent [S15] |
| **307** | Temporary Redirect | The target resource resides temporarily under a different URI [S19]. | Temporary | Equivalent |
| **308** | Permanent Redirect | The target resource has been assigned a new permanent URI [S23]. | Permanent | Equivalent |

### Treatment of Request Method

The primary distinction between these codes (aside from the permanent/temporary nature) is whether the original request method (e.g., POST) is preserved when the user agent performs the automatic redirection.

*   **301 (Moved Permanently) and 302 (Found):** For historical reasons, user agents may change the request method from **POST to GET** for the subsequent request [S5, S12].
*   **303 (See Other):** This code explicitly directs the user agent to perform a retrieval request (**GET or HEAD**) targeting the new URI [S15]. It is primarily used to redirect the output of a POST action to a different resource that can be separately identified, bookmarked, and cached [S16].
*   **307 (Temporary Redirect) and 308 (Permanent Redirect):** These codes were introduced to unambiguously indicate **method-preserving** redirects [S1]. If a user agent receives a 307 or 308, it must not change the request method; these are used specifically when the "POST to GET" behavior of 302 and 301 is undesired [S5, S12].

Sources
  [S3] rfc9110-http-semantics.pdf > 15.4.2. 301 Moved Permanently · p.134
  [S10] rfc9110-http-semantics.pdf > 15.4.3. 302 Found · p.135
  [S15] rfc9110-http-semantics.pdf > 15.4.4. 303 See Other · p.135
  [S19] rfc9110-http-semantics.pdf > 15.4.8. 307 Temporary Redirect · p.136
  [S23] rfc9110-http-semantics.pdf > 15.4.9. 308 Permanent Redirect · p.136
  [S5] rfc9110-http-semantics.pdf > 15.4.2. 301 Moved Permanently · p.134
  [S12] rfc9110-http-semantics.pdf > 15.4.3. 302 Found · p.135
  [S16] rfc9110-http-semantics.pdf > 15.4.4. 303 See Other · p.135
  [S1] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 15. Status Codes > 15.4. Redirection 3xx · p.132-133

Citations: valid

Session opeex0yvs9mev1019tzbo  (follow up: yada ask -s opeex0yvs9mev1019tzbo "...")
