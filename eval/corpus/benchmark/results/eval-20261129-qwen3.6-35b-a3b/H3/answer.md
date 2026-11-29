Based on the text of **RFC 9110: HTTP Semantics** ([D2]), these five status codes are all redirection responses (class "3xx") that require the user agent to take further action via a `Location` header field. However, they differ fundamentally in how long the new URI should be used and whether the original request method is preserved or altered.

### 1. Semantics: Permanence vs. Temporality
The codes pair up into two categories based on whether the move is permanent or temporary.

*   **301 (Moved Permanently) [H4]:** Indicates the target resource has been assigned a **new permanent URI**. Future references should use the new URI, and user agents with link-editing capabilities may permanently update their bookmarks.
*   **308 (Permanent Redirect) [H18]:** Carries the exact same semantics as 301: the resource is now at a **new permanent URI**, and clients should continue to use the original target URI for future requests until it changes. It was added later specifically to provide an unambiguous, method-preserving version of 301.

*   **302 (Found) [H12]:** Indicates the resource resides under a **different URI temporarily**. Clients ought to continue using the original URI for future requests because the redirection may change again.
*   **307 (Temporary Redirect) [H17]:** Carries the exact same semantics as 302: the resource is **temporarily** at a different URI and clients should continue using the original target URI. It was added to clarify that this temporary move is strictly method-preserving.

### 2. Treatment of Request Method Change
The defining difference between these codes lies in what they do with an unsafe request method (like `POST`) during the automatic redirect to the new URI.

| Code | Request Method Behavior | Historical Context & Intent |
| :--- | :--- | :--- |
| **301 Moved Permanently** [S8] | **Allows a change** (typically from `POST` to `GET`). The specification notes that "for historical reasons, a user agent change the request method from POST to GET for the subsequent request." | Historically allowed this method swap; used when the permanent move doesn't require preserving the original payload. |
| **302 Found** [S15] | **Allows a change** (typically from `POST` to `GET`). Like 301, "for historical reasons, a user agent change the request method from POST to GET for the subsequent request." | Originally intended as a temporary move; modern implementations often treat it identically to 301 regarding method changes. |
| **303 See Other** [S19] | **Mandates a change** (typically from `POST` to `GET` or `HEAD`). It redirects to a "different resource" that provides an **indirect response**. | Explicitly designed to allow the output of a `POST` action to redirect the user to a distinct, bookmarkable result page. The new URI is not equivalent to the target URI. |
| **307 Temporary Redirect** [S22-S24] | **Strictly preserves** the original request method. A user agent **MUST NOT** change the request method (e.g., a `POST` remains a `POST`). | Added later in the HTTP history to unambiguously indicate a "method-preserving" temporary redirect, providing a strict alternative to the historical method-swapping of 302. |
| **308 Permanent Redirect** [S17] | **Strictly preserves** the original request method. Like 307, it ensures the subsequent request matches the semantics of the original one (e.g., `POST` remains `POST`). | The permanent counterpart to 307. It provides a strict "method-preserving" alternative to 301 for when the redirect must persist long-term without altering the request method. |

### Summary
*   **Use 301 or 308** if the move is permanent (choosing 308 only if you must ensure the `POST`/method body is resubmitted to the new URI).
*   **Use 302 or 307** if the move is temporary (choosing 307 only if you must ensure the method is preserved, as 302 historically allows it to change to `GET`).
*   **Use 303** when a previous action (usually `POST`) has been completed and you want to direct the user to a *separate, safe resource* (like a "success" page) rather than the result of resubmitting that action.

Sources
  [S8] rfc9110-http-semantics.pdf > 15.4.2. 301 Moved Permanently · p.134
  [S15] rfc9110-http-semantics.pdf > 15.4.3. 302 Found · p.135
  [S19] rfc9110-http-semantics.pdf > 15.4.4. 303 See Other · p.135
  [S17] rfc9110-http-semantics.pdf > 15.4.3. 302 Found · p.135

Citations: valid

Session 6u4sp3sgt8tapmwajztcn  (follow up: yada ask -s 6u4sp3sgt8tapmwajztcn "...")
