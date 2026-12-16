Based on RFC 9110 (HTTP Semantics), here is a comparison of the five status codes—**301, 302, 303, 307, and 308**—focusing on their semantics and how each treats a change of request method:

---

### 301 Moved Permanently [S48-S54]
- **Semantics:** The target resource has been assigned a **new permanent URI**. Future references should use the new URI. It indicates that the old URI is no longer valid.
- **Method Change:** For historical reasons, user agents typically change the request method from **POST to GET** when following the redirect [S50]. This behavior stems from early implementations and can lead to unintended data loss. If preserving the original method is desired, use 308 instead.

### 302 Found [S55-S59]
- **Semantics:** The target resource resides **temporarily** under a different URI. The client should continue using the original target URI for future requests because the redirection may change.
- **Method Change:** Like 301, user agents typically change POST to GET when following the redirect [S57]. Again, this is due to historical implementation choices rather than strict protocol requirements. To preserve the method, use 307 instead.

### 303 See Other [S60-S63]
- **Semantics:** The server redirects the user agent to a **different resource** (indicated by `Location`), which provides an *indirect response* to the original request. The new URI is **not equivalent** to the original target resource [S60]. It is primarily used to let the result of a POST action be retrieved as a bookmarkable, cachable resource.
- **Method Change:** Explicitly requires changing the method to **GET or HEAD**, regardless of the original request method [S61]. This is its defining characteristic.

### 307 Temporary Redirect [S64-S67]
- **Semantics:** The target resource resides **temporarily** under a different URI. The client must continue using the original target URI for future requests, as the redirection can change over time.
- **Method Change:** **Must not** change the request method during automatic redirection [S64]. If the original request was POST, the redirected request is also POST with the same body. This makes it unambiguous and safe for method-preserving redirects.

### 308 Permanent Redirect [S68-S75]
- **Semantics:** The target resource has been assigned a **new permanent URI** (analogous to 301's semantics). Future references should use the new URI. It is functionally the permanent equivalent of 307.
- **Method Change:** Like 307, it **preserves the original request method** [S50, S64]. However, because 308 is a newer standard (June 2014) [S72], older clients may not recognize it.

---

### Summary Table

| Status Code | Meaning | Redirect Type | Method Change? |
|-------------|---------|---------------|-----------------|
| **301** | Moved Permanently | Permanent | POST → GET (historical default) |
| **302** | Found | Temporary | POST → GET (historical default) |
| **303** | See Other | — | Always GET/HEAD |
| **307** | Temporary Redirect | Temporary | **No change** (method preserved) |
| **308** | Permanent Redirect | Permanent | **No change** (method preserved) |

---

### Key Distinctions
1. **Method preservation:** 307 and 308 unambiguously preserve the original request method; 301, 302, and 303 allow or require a change to GET/HEAD.
2. **Permanence vs. temporariness:** 301 and 308 indicate permanent relocation; 302 and 307 are temporary.
3. **Indirect response (303):** Unique in purpose—it provides access to a *representative* resource rather than the original itself.

**Citations:** [S48], [S50], [S55], [S57], [S60], [S61], [S64], [S68], [S72]

Sources
  [S48] rfc9110-http-semantics.pdf > 15.4.2. 301 Moved Permanently · p.134
  [S49] rfc9110-http-semantics.pdf > 15.4.2. 301 Moved Permanently · p.134
  [S50] rfc9110-http-semantics.pdf > 15.4.2. 301 Moved Permanently · p.134
  [S51] rfc9110-http-semantics.pdf > 15.4.2. 301 Moved Permanently · p.134
  [S52] rfc9110-http-semantics.pdf > 15.4.2. 301 Moved Permanently · p.134
  [S53] rfc9110-http-semantics.pdf > 15.4.2. 301 Moved Permanently · p.134
  [S54] rfc9110-http-semantics.pdf > 15.4.2. 301 Moved Permanently · p.134
  [S55] rfc9110-http-semantics.pdf > 15.4.3. 302 Found · p.135
  [S56] rfc9110-http-semantics.pdf > 15.4.3. 302 Found · p.135
  [S57] rfc9110-http-semantics.pdf > 15.4.3. 302 Found · p.135
  [S58] rfc9110-http-semantics.pdf > 15.4.3. 302 Found · p.135
  [S59] rfc9110-http-semantics.pdf > 15.4.3. 302 Found · p.135
  [S60] rfc9110-http-semantics.pdf > 15.4.4. 303 See Other · p.135
  [S61] rfc9110-http-semantics.pdf > 15.4.4. 303 See Other · p.135
  [S62] rfc9110-http-semantics.pdf > 15.4.4. 303 See Other · p.135
  [S63] rfc9110-http-semantics.pdf > 15.4.4. 303 See Other · p.135
  [S64] rfc9110-http-semantics.pdf > 15.4.8. 307 Temporary Redirect · p.136
  [S65] rfc9110-http-semantics.pdf > 15.4.8. 307 Temporary Redirect · p.136
  [S66] rfc9110-http-semantics.pdf > 15.4.8. 307 Temporary Redirect · p.136
  [S67] rfc9110-http-semantics.pdf > 15.4.8. 307 Temporary Redirect · p.136
  [S68] rfc9110-http-semantics.pdf > 15.4.9. 308 Permanent Redirect · p.136
  [S69] rfc9110-http-semantics.pdf > 15.4.9. 308 Permanent Redirect · p.137
  [S70] rfc9110-http-semantics.pdf > 15.4.9. 308 Permanent Redirect · p.137
  [S71] rfc9110-http-semantics.pdf > 15.4.9. 308 Permanent Redirect · p.137
  [S72] rfc9110-http-semantics.pdf > 15.4.9. 308 Permanent Redirect · p.137
  [S73] rfc9110-http-semantics.pdf > 15.4.9. 308 Permanent Redirect · p.137
  [S74] rfc9110-http-semantics.pdf > 15.4.9. 308 Permanent Redirect · p.137
  [S75] rfc9110-http-semantics.pdf > 15.4.9. 308 Permanent Redirect · p.137

Citations: valid

Session od5ddc6d1fqiwl9osunwb  (follow up: yada ask -s od5ddc6d1fqiwl9osunwb "...")
