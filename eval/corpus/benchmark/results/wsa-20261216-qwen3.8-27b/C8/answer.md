RFC 9110 (HTTP Semantics) labels status code **418 as "Unused"** rather than assigning it a real meaning.

According to section **15.5.19, "418 (Unused)"** [S1]:

- The code "was an April 1 RFC that lampooned the various ways HTTP was abused; one such abuse was the definition of an application-specific 418 status code, which has been deployed as a joke often enough for the code to be unusable for any future use."
- As a result, "the 418 status code is **reserved** in the IANA HTTP Status Code Registry," meaning "the status code cannot be assigned to other applications currently."
- It notes that "if future circumstances require its use (e.g., exhaustion of 4NN status codes), it can be re-assigned to another use."
- The section cites **[RFC2324]** (the humorous "Hyper Text Coffee Pot Control Protocol" from April 1) as the origin.

So, in short: RFC 9110 deliberately does **not** give 418 a standard definition (the well-known "I'm a teapot" meaning comes from the joke RFC 2324, not from RFC 9110). The official RFC merely records that 418 is **reserved/unused** because it was taken up by the April 1 joke and is therefore unavailable for normal assignment.

The index also simply lists it as "418 (Unused) (status code)" [S2].

Sources
  [S1] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 15. Status Codes > 15.5. Client Error 4xx > 15.5.19. 418 (Unused) · p.141
  [S2] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > Index > 4 · p.182-183

Citations: valid

Session zyd890x85aqoaabf883m1  (follow up: yada ask -s zyd890x85aqoaabf883m1 "...")
