Based on the ablation studies in the BERT paper (specifically Appendix C.2), the masking strategy used during pre-training impacts fine-tuning and feature-based approaches differently:

**1. Fine-Tuning is Highly Robust**
When the entire pre-trained model is fine-tuned on a downstream task, performance remains surprisingly stable across various masking strategies. Whether you use a pure `[MASK]` strategy (100% replacement) or mix in random tokens (`RND`) or same tokens (`SAME`), the results only fluctuate slightly (e.g., MNLI accuracy stays between 83.6 and 84.4; NER F1 scores stay between 94.6 and 95.4) [S28]. Fine-tuning mitigates pre-training artifacts because the task-specific layers and the transformer weights are adjusted to the downstream data, allowing the model to adapt to whatever masking noise was introduced during pre-training [S3].

**2. Feature-Based Approaches Are Sensitive to Masking Artifacts**
The feature-based approach—which extracts fixed representations from the pre-trained model without fine-tuning them—is much more sensitive to how masking is applied. 
* **The `[MASK]` Token Mismatch:** During pre-training, some tokens are replaced with a special `[MASK]` symbol. In feature-based usage, this artificial token never appears in the actual task data, creating a distribution mismatch between what the model saw during pre-training and what it sees at inference [S24]. Because the representations are "frozen," the model cannot learn to adjust for this missing signal. Consequently, using a 100% `MASK` strategy severely degrades feature-based performance (dropping NER F1 to 94.0 from ~94.9) [S28].
* **The Pure `RND` Strategy Fails:** Replacing masked tokens exclusively with random words also performs poorly (MNLI drops to 83.6). Random replacements disrupt the natural distribution of the text so heavily that the model struggles to learn meaningful contextual language understanding capabilities, harming both fine-tuning and feature extraction [S28].

**3. Why the Mixed Strategy (80/10/10) Works Best**
The final strategy—masking 15% of tokens and then using an **80% `MASK` / 10% `SAME` / 10% `RND`** split—is optimal because it balances learning with realism:
* It provides a strong enough signal to learn deep bidirectional context by predicting the `[MASK]` token frequently (80%).
* The 10% `SAME` rate biases representations toward observing actual tokens, helping the model generalize when `[MASK]` is absent in downstream feature-based applications.
* The 10% `RND` rate prevents the model from overfitting to specific tokens and acts as regularization without destroying the language structure [S28].

In summary, while **fine-tuning can absorb almost any masking strategy** through parameter updates, **feature-based results require a carefully balanced mixed strategy** to ensure the frozen embeddings remain robust and do not rely on artifacts (like the `[MASK]` token) that are absent during actual deployment.

Sources
  [S28] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16
  [S3] document-001.pdf > BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding > C Additional Ablation Studies > C.2 Ablation for Different Masking Procedures · p.16
  [S24] document-001.pdf > C.2 Ablation for Different Masking Procedures · p.16

Citations: valid

Session bao3188ykme254i6uic2p  (follow up: yada ask -s bao3188ykme254i6uic2p "...")
