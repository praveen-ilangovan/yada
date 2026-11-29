RFC 9110 covers status code 418 in Section 15.5.19, titled "418 (Unused)" [S1]. It explains:

- **418 has no meaning of its own in this specification** — the section is simply labeled "418 (Unused)," and the index lists it the same way, "418 (Unused) (status code)" [S2].
- **Its history:** 418 originates from RFC 2324, the "Hyper Text Coffee Pot Control Protocol," an April 1 Fools' Day document that lampooned the various ways HTTP was abused. One such joke was defining 418 as an application-specific status code (the "I'm a teapot" code) [S1].
- **Current status:** because the code has been deployed as a joke often enough that it has become unusable for any future real purpose, **the 418 status code is reserved in the IANA HTTP Status Code Registry** — meaning it cannot currently be assigned to other applications [S1].
- **Future possibility:** if circumstances later require it (for example, exhaustion of available 4NN status codes), it **can be re-assigned to another use** [S1].

In short, RFC 9110 does not give 418 any defined meaning — it acknowledges the code's origin in the RFC 2324 joke and notes that it is reserved (unusable) but could be reassigned in the future. [S1, S2]

Sources
  [S1] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 15. Status Codes > 15.5. Client Error 4xx > 15.5.19. 418 (Unused) · p.141
  [S2] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > Index > 4 · p.182-183

Citations: valid

Session 15b6x4lwk3dvotbp4b4qp  (follow up: yada ask -s 15b6x4lwk3dvotbp4b4qp "...")
