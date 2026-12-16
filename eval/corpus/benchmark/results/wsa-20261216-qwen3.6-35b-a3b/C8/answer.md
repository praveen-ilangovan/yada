According to **RFC 9110 (HTTP Semantics), Section 15.5.19**, status code **418** is officially designated as **"Unused"**. The document states:

> 418 was defined by an April Fools' Day RFC ([RFC 2324], "Hyper Text Coffee Pot Control Protocol") that lampooned the various ways HTTP was abused; one such abuse was the definition of an application-specific 418 status code. This code has since been deployed as a joke often enough for it to be considered unusable for any future legitimate use.

Consequently, RFC 9110 mandates two key points regarding its handling:
1. **It is reserved in the IANA HTTP Status Code Registry**, meaning it currently cannot be assigned to other applications or standard use cases. 
2. **It remains reassignable in the future** if circumstances require it (e.g., exhaustion of available 4xx status codes).

In short, RFC 9110 treats 418 as a historically significant but permanently reserved "joke" code that must be kept free of new technical definitions.

Citations: unverifiable
  - the answer cites no FEU or block keys (S#)

Session hhvdl2mmai3fylodg0qn5  (follow up: yada ask -s hhvdl2mmai3fylodg0qn5 "...")
