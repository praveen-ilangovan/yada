Safety describes what the client is asking the method to do: a safe method is essentially read-only, with no requested or expected state change. GET, HEAD, OPTIONS, and TRACE are safe; implementation side effects such as logging do not change that classification. Idempotency instead concerns repetition: identical requests have the same intended server effect as one request. PUT and DELETE, as well as all safe methods, are idempotent. These properties concern the requested effect, not every incidental server side effect. [S11] [S1]

That distinction guides automation and recovery. Safety permits spiders and prefetching to use methods without expecting harmful changes, and lets user agents constrain or flag unsafe actions; resource owners must not hide a destructive action behind a safe-looking GET. Idempotency permits automatic retry after a communication failure before a response is received, even if the first attempt may have succeeded. A client generally should not automatically retry a non-idempotent method absent evidence its semantics are idempotent or that the original was not applied; a POST can nevertheless be retried when the client knows it is safe for that resource. [S11] [S13] [S1]

Conditional request fields do not replace a method’s semantics: they add a precondition that must be tested before the method is applied. They support cache validation (especially conditional GET) and protect state-changing operations such as PUT or DELETE from lost updates. Preconditions depend on the method: a failed If-None-Match yields 304 for GET/HEAD but 412 for other methods; failed preconditions generally prevent the method from being applied. The specification even allows a success response where a state-changing request appears already applied, which can help when a response was lost, but warns of risks in concurrent, non-cooperative updates. [S4] [S3] [S6] [S7]

Elsewhere, method semantics govern request/response content (PUT content describes the desired resulting state; POST content is information to process), and caching is not implied by safety or idempotency: a method definition must explicitly provide caching rules. New methods therefore need to specify whether they are safe, idempotent, cacheable, and conditionally usable, including how a server handles failed conditions. [S35] [S25] [S29]

Findings
  1. Safe methods are essentially read-only from the client’s requested perspective; GET, HEAD, OPTIONS and TRACE are safe, and this supports automated retrieval/prefetching while requiring unsafe actions not to be triggered by safe requests. [S11, S13]
  2. Idempotency means repeated identical requests have the same intended effect as one; PUT, DELETE, and safe methods are idempotent. This property permits retry after uncertain communication failure, while automatic retries of non-idempotent methods are generally discouraged absent a basis for doing so. [S1]
  3. Conditional headers add preconditions to method semantics, supporting cache validation and lost-update protection; method type determines outcomes such as 304 for GET/HEAD versus 412 for other methods when If-None-Match fails. [S4, S3, S6, S7]
  4. Method semantics also define request/response content meaning, and caching requires explicit method-specific rules; new method specifications must address safety, idempotency, caching, and conditional use. [S35, S25, S29]

Sources
  [S11] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 9. Methods > 9.2. Common Method Properties > 9.2.1. Safe Methods · p.72-73
  [S13] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 9. Methods > 9.2. Common Method Properties > 9.2.1. Safe Methods · p.73
  [S1] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 9. Methods > 9.2. Common Method Properties > 9.2.2. Idempotent Methods · p.73-74
  [S4] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 9. Methods > 9.1. Overview · p.71-72
  [S3] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 13. Conditional Requests · p.106
  [S6] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 13. Conditional Requests > 13.2. Evaluation of Preconditions > 13.2.2. Precedence of Preconditions · p.115
  [S7] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 13. Conditional Requests > 13.1. Preconditions > 13.1.4. If-Unmodified-Since · p.112-113
  [S35] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 6. Message Abstraction > 6.4. Content > 6.4.1. Content Semantics · p.43
  [S25] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 9. Methods > 9.2. Common Method Properties > 9.2.3. Methods and Caching · p.74
  [S29] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 16. Extending HTTP > 16.1. Method Extensibility > 16.1.2. Considerations for New Methods · p.144-145

Session ilhowpx5sq4f1zzlwfuhy  (follow up: yada ask -s ilhowpx5sq4f1zzlwfuhy "...")
