Based on RFC 9110 *HTTP Semantics* ([D2]), here is a comparison of the five redirection status codes:

---

## 1. Temporal Nature: Permanent vs. Temporary

- **301 Moved Permanently [S1]** and **308 Permanent Redirect [S12, S14–S19]** indicate that the target resource has been assigned a *new permanent URI*. Future references should use the new URI. They suggest user agents with link-editing capability can permanently replace old references (though this is typically ignored unless the connection is secured and the server is trusted).

- **302 Found [S6]** and **307 Temporary Redirect [S11]** indicate that the target resource resides *temporarily* under a different URI. The client ought to continue using the original target URI for future requests.

- **303 See Other [S9]** does not classify as permanent or temporary in the same way—it indicates the server is redirecting to a *different* resource entirely, intended to provide an *indirect response* to the original request. The new URI is explicitly *not considered equivalent* to the target URI.

---

## 2. How Each Treats a Change of Request Method

This is the most consequential distinction among these codes:

### **Method-Preserving Redirects (method is kept as-is)**

- **307 Temporary Redirect [S11]**: MUST NOT change the request method. A POST remains a POST, with its body intact, on the redirected request. The RFC states this unambiguously.

- **308 Permanent Redirect [S12]**: Like 307 but permanent. It also MUST NOT change the request method. It was added in June 2014 ([RFC 7538]) specifically to resolve ambiguity around 301's method-changing behavior [S2].

### **Method-Changing Redirects (method typically changes to GET)**

- **301 Moved Permanently [S1]**: For historical reasons, user agents change the request method from POST to GET on the subsequent request. The RFC notes: *"If this behavior is undesired, the 308 status code can be used instead."* This means 301 is *not* method-preserving in practice.

- **302 Found [S6]**: Similarly, for historical reasons, user agents change POST to GET. The RFC explicitly says: *"If this behavior is undesired, the 307 status code can be used instead."* Like 301, it effectively changes the method in practice.

- **303 See Other [S9]**: Explicitly designed to change the method. When a POST (or any other method) triggers a 303, the user agent performs a *retrieval request* targeting the new URI—specifically a GET or HEAD request. Its primary use case is letting a server redirect the output of a POST action to a separate, separately identifiable and cacheable resource [S9, S10].

---

## 3. Summary Table

| Code | Name | Temporal? | Request Method on Redirect |
|------|------|-----------|--------------------------|
| **301** | Moved Permanently | Permanent | POST → GET (historically) |
| **302** | Found | Temporary | POST → GET (historically) |
| **303** | See Other | Neither (indirect) | Explicitly changed to GET/HEAD |
| **307** | Temporary Redirect | Temporary | **Preserved** (no change) |
| **308** | Permanent Redirect | Permanent | **Preserved** (no change) |

---

## 4. Key Design Insight from the RFC History [S2]

The note in section 15.4 explains the evolution: In HTTP/1.0, 301 and 302 were originally defined as method-preserving at CERN, but early user agents split on this behavior—some kept POST, others safely changed to GET. Prevailing practice converged on changing to GET. This ambiguity led to the later addition of **307** (Temporary Redirect) and **308** (Permanent Redirect) in RFC 7538 (June 2014) to *unambiguously indicate method-preserving redirects*. Meanwhile, **303** was always intended for redirection with a method change to GET.

---

In short: use **307/308** when you need the request method preserved; use **301/302** when POST-to-GET conversion is acceptable (which it often is); and use **303** when you *want* the redirect to be a GET/HEAD retrieval, particularly after processing a POST.

Sources
  [S1] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 15. Status Codes > 15.4. Redirection 3xx > 15.4.2. 301 Moved Permanently · p.134
  [S12] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 15. Status Codes > 15.4. Redirection 3xx > 15.4.9. 308 Permanent Redirect · p.136-137
  [S14] rfc9110-http-semantics.pdf > 15.4.9. 308 Permanent Redirect · p.136
  [S15] rfc9110-http-semantics.pdf > 15.4.9. 308 Permanent Redirect · p.137
  [S16] rfc9110-http-semantics.pdf > 15.4.9. 308 Permanent Redirect · p.137
  [S17] rfc9110-http-semantics.pdf > 15.4.9. 308 Permanent Redirect · p.137
  [S18] rfc9110-http-semantics.pdf > 15.4.9. 308 Permanent Redirect · p.137
  [S19] rfc9110-http-semantics.pdf > 15.4.9. 308 Permanent Redirect · p.137
  [S6] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 15. Status Codes > 15.4. Redirection 3xx > 15.4.3. 302 Found · p.135
  [S11] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 15. Status Codes > 15.4. Redirection 3xx > 15.4.8. 307 Temporary Redirect · p.136
  [S9] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 15. Status Codes > 15.4. Redirection 3xx > 15.4.4. 303 See Other · p.135
  [S2] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 15. Status Codes > 15.4. Redirection 3xx · p.132-133
  [S10] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 9. Methods > 9.3. Method Definitions > 9.3.3. POST · p.77

Citations: valid

Session 3b8x4oubddajxwve2s3qu  (follow up: yada ask -s 3b8x4oubddajxwve2s3qu "...")
