# Causal Extraction

Causal extraction is meant to extract the causal relationships between events, developments, attitudes, motivations, and conditions. For example, an event can cause an event, a condition can cause an attitude, an event can cause a condition, a motivation can cause an event, etc.

## How to Extract a Causal Claim

When looking for a causal claim, we seek to identify the cause and effect being described in the text. This isn't a task of deep contextual analysis-the cause and effects we're looking for will be explicitly stated. For each causal claim, the idea is to extract the following 3 spans and transcribe them verbatim, regardless of any errors or writing mistakes.

- **quote**, the full span of text that encompasses the whole causal relationship
- **cause**, the span of text within the quote that most accurately describes the cause
- **effect**, the span of text within the quote that most accurately describes the effect

For example,

- quote: the strikers' executive who have intimidated the con-swains, engineers and other hands manning the launches. In consequence, the launches cease running from to-day.
- cause: the strikers' executive who have intimidated the con-swains, engineers and other hands manning the launches.
- effect: the launches cease running from to-day.



If the cause and effect are clearly implied, even if not explicitly stated with a causal term (like "in consequence" in the example above), it's still acceptable to extract that cause and effect. For example,

- quote: the crowd of strikers adopted a very hostile attitude and stones were thrown. The bodyguard of the Government official, acting in accordance with instructions, fired and killed 11 of the strikers, besides wounding many more.
- cause: the crowd of strikers adopted a very hostile attitude and stones were thrown.
- effect: The bodyguard of the Government official, acting in accordance with instructions, fired and killed 11 of the strikers, besides wounding many more.

## Determining the Span Bounds

When a **pronoun** is the direct reference of the causal phrase, and refers to an event or development that was stated earlier, use the more descriptive span rather than just the pronoun. For example,

- quote: Captain Dollar was interviewed whilst in Shanghai last week on the present situation there and stated that he was firmly of the belief that a foreign inspiration was really at the bottom of it.
- cause: a foreign inspiration
- effect: the present situation there


If the span ends with trailing **punctuation**, we include it in the extraction. For example,

- quote: their junks have seldom got through the strike pickets' cordons..
- cause: the strike pickets' cordons..
- effect: their junks have seldom got through



Include the **causal verb** in the effect span if and only if it's necessary to understand what the exact effect was. Include informative verbs like "paralysed", "encouraging", "reveals", "preventing", and "destroyed". Do NOT include verbs that are unnecessary for understanding the effect, like "is causing". Never include the causal verb in the cause span.
