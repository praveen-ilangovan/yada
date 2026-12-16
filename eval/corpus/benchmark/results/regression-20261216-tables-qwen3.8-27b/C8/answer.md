RFC 9110 addresses status code 418 in Section 15.5.19, titled **"418 (Unused)"** [S1]. Here is what it says:

- **Origin:** The 418 status code originated in [RFC 2324], the famous April 1 Fools' Day RFC that lampooned various ways HTTP was abused. One such abuse was the definition of an application-specific 418 status code (popularly known as "I'm a teapot").
- **Current status:** The code has been deployed as a joke "often enough for the code to be unusable for any future use." Therefore, **418 is reserved in the IANA HTTP Status Code Registry**, meaning it **cannot be assigned to other applications currently**.
- **Future possibility:** If future circumstances require its use (e.g., exhaustion of the 4NN status code range), it **can be re-assigned to another use**.

The index entry further confirms its official designation as **"418 (Unused) (status code)"** [S2].

In summary, RFC 9110 formally marks 418 as **reserved and unused**, acknowledging its cultural origin as a joke while noting it could theoretically be repurposed in the future.

Sources
  [S1] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > 15. Status Codes > 15.5. Client Error 4xx > 15.5.19. 418 (Unused) · p.141
  [S2] rfc9110-http-semantics.pdf > RFC 9110 HTTP Semantics > Index > 4 · p.182-183

Citations: valid

Session buvn1w0r7buxwf81w5vvn  (follow up: yada ask -s buvn1w0r7buxwf81w5vvn "...")
