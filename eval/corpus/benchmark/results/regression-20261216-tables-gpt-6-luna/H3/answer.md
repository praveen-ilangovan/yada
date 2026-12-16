| Code | Semantics | What happens to the request method on an automatic redirect |
|---|---|---|
| **301 Moved Permanently** | The resource has a new permanent URI; future references should use it. The response’s `Location` identifies the preferred new URI. | For historical reasons, a user agent may change **POST to GET**. If preserving the method is desired, use 308 instead. [S59–S61] |
| **302 Found** | The resource is temporarily at a different URI; clients should keep using the original URI for future requests because the redirect may change. | For historical reasons, a user agent may change **POST to GET**. If that is undesired, use 307 instead. [S66–S68] |
| **303 See Other** | Directs the user to a *different* resource that can provide an indirect response to the original request; the new URI is not equivalent to the original. Commonly used after POST so its result can be separately identified, bookmarked, or cached. [S71–S72] | The follow-up is a **retrieval request**—GET or HEAD in HTTP—rather than a replay of the original method. [S71] |
| **307 Temporary Redirect** | The resource is temporarily at a different URI; clients should continue using the original URI for future requests. [S90] | The user agent **must not change the request method** when automatically following the redirect. [S90, S92] |
| **308 Permanent Redirect** | The resource has a new permanent URI; future references should use it. [S94–S96] | It is the permanent counterpart to 307: it is a **method-preserving redirect**. The RFC groups 307 and 308 as unambiguously method-preserving, and contrasts 308 with the POST-to-GET behavior possible under 301. [S16, S61] |

**In short:** 301/308 are permanent and 302/307 temporary. Within each pair, 301 and 302 permit the historical POST-to-GET behavior; 307 and 308 preserve the method. 303 is different: it redirects to an indirect-result resource using GET or HEAD. [S16, S61, S68, S71, S90]

Sources
  [S59] rfc9110-http-semantics.pdf > 15.4.2. 301 Moved Permanently · p.134
  [S60] rfc9110-http-semantics.pdf > 15.4.2. 301 Moved Permanently · p.134
  [S61] rfc9110-http-semantics.pdf > 15.4.2. 301 Moved Permanently · p.134
  [S66] rfc9110-http-semantics.pdf > 15.4.3. 302 Found · p.135
  [S67] rfc9110-http-semantics.pdf > 15.4.3. 302 Found · p.135
  [S68] rfc9110-http-semantics.pdf > 15.4.3. 302 Found · p.135
  [S71] rfc9110-http-semantics.pdf > 15.4.4. 303 See Other · p.135
  [S72] rfc9110-http-semantics.pdf > 15.4.4. 303 See Other · p.135
  [S90] rfc9110-http-semantics.pdf > 15.4.8. 307 Temporary Redirect · p.136
  [S92] rfc9110-http-semantics.pdf > 15.4.8. 307 Temporary Redirect · p.136
  [S94] rfc9110-http-semantics.pdf > 15.4.9. 308 Permanent Redirect · p.136
  [S95] rfc9110-http-semantics.pdf > 15.4.9. 308 Permanent Redirect · p.137
  [S96] rfc9110-http-semantics.pdf > 15.4.9. 308 Permanent Redirect · p.137
  [S16] rfc9110-http-semantics.pdf > 15.4. Redirection 3xx · p.132

Citations: valid

Session cutnnc8j4uco5sd716c8x  (follow up: yada ask -s cutnnc8j4uco5sd716c8x "...")
