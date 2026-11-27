“Selected representation” is the hinge connecting all four concepts. A resource can have multiple representations, and content negotiation (typically using request preferences) selects the one applicable to a particular request. That selected version—not an abstract, representation-independent resource—is what HTTP uses to evaluate conditional requests and to build relevant responses. Validators such as ETags describe the selected representation; an ETag can distinguish simultaneously valid negotiated variants, and strong tags for encoded versus unencoded data need to differ. Conditional headers then test that representation’s validator/state, potentially yielding a normal response, 304, or a precondition failure. Range requests operate on the data of that same selected representation: a satisfiable Range can produce 206, but only after ordinary preconditions are evaluated; If-Range ties the requested fragment to a validator, returning the range if it matches, or the full current selected representation if it does not.

Findings
  1. A resource may have multiple representations, usually selected by content negotiation; the selected representation supplies the data and metadata for evaluating conditional requests and constructing 200, 206, and 304 responses to GET. [S25]
  2. Validators convey a current validator for the selected representation; ETags differentiate representations of one resource, including variants produced by content negotiation, and the RFC illustrates distinct strong ETags for gzip and unencoded variants. [S12, S14, S15]
  3. Range requests ask for subranges of the selected representation’s data; normal preconditions are evaluated first, and a qualifying range can yield 206, while Range is ignored if the conditional GET would otherwise yield 304. [S6, S1]
  4. If-Range compares a supplied validator with the selected representation: on a match the requested range is processed; on mismatch the Range is ignored and the full new selected representation is sent. [S2, S11]

Sources
  [S25] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 3. Terminology and Core Concepts > 3.2. Representations · p.18-19
  [S12] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 8. Representation Data and Metadata > 8.8. Validator Fields · p.64-65
  [S14] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 8. Representation Data and Metadata > 8.8. Validator Fields > 8.8.3. ETag · p.68-69
  [S15] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 8. Representation Data and Metadata > 8.8. Validator Fields > 8.8.3.3. Example: Entity Tags Varying on Content-Negotiated Resources · p.70-71
  [S6] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 14. Range Requests > 14.2. Range · p.119
  [S1] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 14. Range Requests > 14.2. Range · p.120
  [S2] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 13. Conditional Requests > 13.1. Preconditions > 13.1.5. If-Range · p.113
  [S11] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 13. Conditional Requests > 13.1. Preconditions > 13.1.5. If-Range · p.113-114

Session i51dmbi67bklmq3vb7ly9  (follow up: yada ask -s i51dmbi67bklmq3vb7ly9 "...")
