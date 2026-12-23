# Methods

## 1. Design

This study asks which causes of the Hongkong strike of 1925–26 appeared in the *China Mail*, a British-owned Hongkong daily, and how often. It tests six candidate causes:

- **H1, Anti-foreign sentiment:** nationalist anger, resentment of foreign privilege and unequal treaties, discrimination, or sympathy with compatriots in Shanghai.
- **H2, Working conditions:** lack of labour laws, low wages and long hours, or the cost of living.
- **H3, Shootings:** the shootings at Shaji (Canton) and in Shanghai.
- **H4, Canton support:** the Canton authorities ordering the strike, or sustaining it with pay, food, housing, transport and pickets.
- **H5, Communist agitators:** Bolshevik or Communist agitators, or Soviet agents and propaganda.
- **H6, Intimidation:** workers being forced out by threats, coercion or secret societies.

Each hypothesis is that the newspaper printed statements attributing the strike to that cause. Hypotheses are assessed first by whether such statements occur, and then by how often they occur relative to the others. The unit of analysis is the *causal claim*: a passage stating that one thing brought about another. The method records what was said to have caused the strike, not what did cause it.

The overall design follows Tan et al. (2023), who build causal knowledge graphs from news in two steps: extracting cause–effect relations from text, then grouping causes and effects by meaning so that differently worded reports meet at the same node. We differ in the second step. Tan et al. let topics emerge by clustering; we assign each cause to one of the six categories fixed in advance, because the aim is to test named explanations. Figure 1 shows the pipeline.

```mermaid
flowchart TD
    A["Page scans<br/>3,592 pages"] --> B["Fast OCR and keyword scoring"]
    B --> C["High-quality OCR<br/>806 pages"]
    C --> D["Article reconstruction<br/>11,354 news articles"]
    D --> E["Keyword selection<br/>2,439 articles"]
    E --> F["Claim extraction<br/>2,089 claims proposed"]
    F --> G["Automatic checks<br/>1,578 claims kept"]
    G --> H["Rewriting as standard descriptions<br/>3,078 distinct descriptions"]
    H --> I["Anchor-based classification"]
    I --> J["Seven-node graph<br/>[N] strike claims"]
```

*Figure 1. The pipeline from page scans to graph.*

## 2. Source

The source is the *China Mail* from 1 May 1925 to 30 April 1926, in page scans from the Hong Kong Public Libraries digital collection. The window concentrates on the strike's first year: twelve months, starting the month before the strike began in June 1925. The collection yielded 305 issues and 3,592 page images.

## 3. Text recognition and page selection

Much of each issue is advertising, shipping lists, sport and court news, and accurate text recognition took two to three minutes a page. We therefore worked in two passes.

In the first pass, a fast optical character recognition (OCR) model, PP-OCRv5 mobile, read every page. Its output was too error-prone to analyse, but good enough to find relevant pages. Each page was scored on two vocabularies: seven concepts naming strike action directly (such as *strike*, *boycott* and *picket*) and 28 concerning labour and unrest (such as *union*, *wage*, *agitation* and *Shameen*):

> page score = 3 × (strike concepts present) + (labour and unrest concepts present)

Each concept counted once per page, so repetition did not raise the score. Matching allowed for small spelling errors, so that misreadings such as "gtrikes" were still found, unless the word was itself an ordinary word in cleanly transcribed pages.

In the second pass, selected pages were transcribed with PaddleOCR-VL, which detects the page layout and reads each block of text with a vision-language model. The standard rule was a score of 8 or more, met by 590 of the pages used. Two groups below that score were also included. Every page of the issues of 1–13 June 1925 was transcribed, along with one page of 16 June, adding 138 lower-scoring pages. A further 76 pages from May–July 1925 were added using a combined score, which also counted 13 concepts linked to proposed explanations of the strike (such as *Bolshevik*, *intimidation*, *Kuomintang* and *patriotism*), with a threshold of 7. Coverage is therefore denser for the first three months than for later ones, and counts should not be compared between months.

In all, 806 pages were transcribed. Two could not be divided into columns and were left out, leaving 804.

## 4. Article reconstruction and selection

The OCR software's reading order often jumped between columns, joining unrelated stories. We rebuilt articles from the position of each text block instead. Blocks were grouped into columns and read top to bottom. A headline in capitals, or a large vertical gap, began a new article, and text running over the foot of a column was rejoined to its continuation where the break fell mid-sentence. Units that read as advertising, judged by their layout and trade vocabulary, were removed.

This produced 11,354 news articles. An article was kept for extraction if its headline or text contained a strike term or a term from the 13 explanation concepts, which selected 2,439 articles (about 619,000 words). Reconstruction is imperfect: some stories remain split, which is more likely to hide a causal claim than to create a false one.

## 5. Extracting causal claims

Claims were extracted with Qwen 3.5 (9 billion parameters, 8-bit), an open-weight large language model run on a local computer. A local model keeps the exact version fixed and available for later replication. Temperature, which controls randomness in the output, was set to 0 so that results would be as repeatable as possible.

The model received one whole article at a time, with written rules and four worked examples from the same newspaper, one of which contained no valid claim. Some of the example articles also belong to the corpus. The rules, settled by judging real passages before the run, asked for *explicit* claims only:

- **Included:** stated reasons and results ("owing to", "in consequence of"); a named cause with a causal verb; actions taken against a named threat; protests or demands about something; reasons given to justify an action; reported and hedged claims, where the causal link itself was clear.
- **Excluded:** events merely placed side by side or in sequence; causal verbs with no named cause; predictions; and denials that one thing caused another.

For each claim the model first wrote a short justification, then copied the supporting quotation, then stated the cause and effect as short phrases. Claims were extracted whether or not they concerned the strike. Two articles failed because the model did not return usable output, leaving 2,437. The model proposed 2,089 claims.

## 6. Automatic checks

Each proposed claim passed three checks:

1. **Quotation.** The quotation had to appear in the article, either exactly or with a similarity of at least 95 per cent, in which case the article's own wording was substituted. This removed 146 claims.
2. **Repetition within an article.** Identical claims from the same article were merged, removing 10.
3. **Causal link.** In a separate step, the same model saw only the quotation, cause and effect, and judged whether the quotation stated the link under the rules above. This removed 355.

The remaining 1,578 claims come from 867 articles. Each keeps its quotation, headline, date and page, so any count can be traced back to the printed text.

## 7. Rewriting causes and effects

The same event is reported in many ways, and short phrases such as "the trouble" mean little outside their article. The model therefore rewrote each cause and each effect as one self-contained sentence of roughly 8 to 25 words, using only what the article said. Each sentence states who did what and where, omits hedges, and ends with a short general phrase naming the kind of event, such as "a labour stoppage". The model also recorded where the cause and the effect took place, or "unknown" if the article did not make this clear. Claims about what would have happened were restated as what did happen. The 1,578 claims gave 3,078 distinct descriptions.

## 8. Classifying claims by cause

Descriptions were assigned to categories by similarity of meaning. An *embedding* model turns a sentence into a list of numbers, a vector, so that sentences with similar meanings have vectors pointing in similar directions. *Cosine similarity* measures how closely two vectors align, with 1 meaning the same direction. We used qwen3-embedding (8 billion parameters), instructed to place descriptions of the same event close together.

Each category is represented by two to five *anchor sentences*, written in the same style as the descriptions (Appendix A). The strike itself has three, covering the general strike, the departure of workers for Canton, and the boycott. The categories were drawn from the historical literature. The wording and grouping of the anchors were then refined after a first run on this corpus, so they were not fixed independently of the data. A similar approach is used by Schmidt et al. (2025), who map topics in economic news to predefined anchor terms by cosine similarity. They then correct the mapping by hand; we did not.

A description's similarity to a category is its highest similarity to any of that category's anchors. Classification then takes two steps:

1. **Is the claim about this strike?** The effect must be closer to the strike anchors than to any cause category, and its recorded place must be Hongkong or Canton (including Kowloon, Shameen and Kwangtung) or unknown. Effects placed elsewhere are excluded. Unknown places are allowed because articles about the local strike often do not name its location.
2. **Which cause does it give?** The cause is assigned to the closest of the six categories.

In both steps, the best match must reach a similarity of at least 0.65 and exceed the next-best category by at least 0.02. Causes that fail this test are labelled "other". They are reported separately and remain in the total.

Table 1 follows one claim through the process.

| Stage | Content |
|---|---|
| Source | *China Mail*, 30 July 1925, p. 4 |
| Quotation | "the strike was caused by intimidation carried out by a small section of the labouring community" |
| Extracted cause → effect | intimidation carried out by a small section of the labouring community → strike |
| Cause description | "Intimidation by a small section of the labouring community occurs, a coercive tactic." |
| Effect description | "A strike takes place, a labour dispute." (place: unknown) |
| Effect match | Strike, similarity 0.86 |
| Cause match | Intimidation, similarity 0.83 (next: Communist agitators, 0.64) |
| Result | Adds one to the arrow from Intimidation to the strike |

*Table 1. One claim from print to graph.*

## 9. The graph

The result is a directed graph with seven nodes: the six causes and the Hongkong strike. An arrow runs from a cause to the strike if at least one claim asserts that link. Following Tan et al. (2023), arrows are weighted by the number of supporting statements. They count sentences; we count claims. Formally, if *S* is the set of claims whose effect is the strike, the weight of the arrow from cause *k* is:

> w(k) = number of claims in *S* whose cause is assigned to category *k*

The weights and the "other" claims together sum to the size of *S*. Of the 1,578 claims, **[N]** concern the strike; **[N]** of these were assigned to one of the six causes and **[N]** to "other". In the interactive version of the graph, selecting an arrow shows the quotations behind it.

## 10. Checking the method

Because the similarity threshold is a matter of judgement, classification was repeated at 0.60 and 0.70. It was also repeated under a stricter place rule, admitting only effects explicitly located in Hongkong or Canton. **[Refer to the table of counts under each setting.]**

The claims in *S* were also checked by hand against the printed text. **[To complete: criteria, number checked, share judged correct.]**

## 11. Limitations

- **Coverage.** The corpus is one newspaper, and mostly pages dense in strike vocabulary. Brief mentions on other pages are under-represented.
- **Explicit claims only.** Causes that were implied, or suggested by placing reports side by side, are not counted.
- **Denials.** The method does not record denials, and can misread them. On 28 July 1925 the paper reported a meeting's protest against the suggestion "that troubles here and in China are due to bad labour conditions in the Far East". The pipeline stored the rejected explanation as a claim. In the first run its effect was too general to match the strike, so it was not counted, but similar cases may have been.
- **Who is speaking.** The graph does not distinguish the paper's own voice from those it quotes, so counts show what it printed, not what its editors believed.
- **Classification.** Similarity captures topic better than exact meaning. The categories also overlap: anger at the shootings, for example, lies between H1 and H3. The 0.02 margin sends the closest cases to "other".
- **Small numbers.** Few claims both concern the strike and name one of the six causes, so small differences between arrows should be read with caution.

## References

Schmidt, Tobias, Kai-Robin Lange, Matthias Reccius, Henrik Müller, Michael Roos, and Carsten Jentsch. 2025. "Identifying Economic Narratives in Large Text Corpora: An Integrated Approach Using Large Language Models." arXiv:2506.15041.

Tan, Fiona Anting, Debdeep Paul, Sahim Yamaura, Koji Miura, and See-Kiong Ng. 2023. "Constructing and Interpreting Causal Knowledge Graphs from News." arXiv:2305.09359.

## Appendix A. Anchor sentences

Place names follow the newspaper's spelling ("Shakee" for Shaji).

**Hongkong strike (effect)**

- Chinese workers in Hongkong go on strike, a general strike.
- Workers leave Hongkong for Canton, an exodus of labour.
- A boycott of British trade and shipping, a boycott.

**H1 Anti-foreign sentiment**

- Chinese patriotic anger at the shooting of students in Shanghai, a nationalist protest.
- Chinese resentment of foreign privilege and unequal treaties, an anti-foreign movement.
- Workers strike in sympathy with their compatriots in Shanghai, a patriotic protest.
- Chinese workers are paid far less than foreigners for the same work, a racial wage disparity.
- Chinese employees suffer discrimination and ill-treatment by foreign employers, a workplace grievance.

**H2 Working conditions**

- Workers demand labour laws to protect them from exploitation, a labour reform demand.
- Workers seek higher wages and shorter working hours, an economic grievance.
- Workers cannot afford rising rents and the price of rice, a cost-of-living grievance.

**H3 Shootings**

- The shooting of Chinese demonstrators at Shakee in Canton, a massacre.
- Police fire on Chinese students in Shanghai, a shooting.

**H4 Canton support**

- The Canton Government orders and directs the strike, a political intervention.
- Canton authorities pay, feed and house strikers who leave Hongkong, strike support.
- Canton provides transport for workers leaving Hongkong, an organised evacuation.
- Canton pickets prevent strikers returning to Hongkong, picket enforcement.

**H5 Communist agitators**

- Bolshevik agitators instigate the strike, a Communist conspiracy.
- Soviet agents and Communist propaganda stir up labour unrest, a Bolshevik plot.

**H6 Intimidation**

- Workers are forced to strike by threats and intimidation, coercion.
- Secret societies compel workers to stop work by threats, intimidation.

Instruction given to the embedding model:

> Represent this event from a 1925 Hongkong newspaper so that descriptions of the same event are close, and different events are far apart, even if they share a topic.

## Appendix B. Prompts

Worked examples are omitted.

### B.1 Claim extraction

```text
You extract causal claims from 1925 China Mail (Hongkong) newspaper text. OCR errors are expected.
Go through the text sentence by sentence. Extract a claim only when the text directly and clearly says that one named thing brought about another. Both the cause and the effect must be stated in the text. Do not infer links a reader might guess.

EXTRACT:
- a stated reason or result: because, due to, owing to, on account of, in view of, since, as a result of, in consequence of, the cause of, led to
- a named cause acting through a causal verb: "the meeting forced the Chairman to sign"
- an action taken to protect against or deal with a named threat: the threat is the cause, the action is the effect
- a protest, reply or demand about something: the thing it is about is the cause, the protest, reply or demand is the effect
- a reason a speaker gives to justify an action: the reason is the cause, the action is the effect
- "had X happened, Y would have followed" about real past events: keep X and Y as written
- claims by officials, speakers or reports, and hedged claims ("it is said", "reported", "believed"), if the causal link itself is clear
- any such claim, whether or not it concerns the strike

DO NOT EXTRACT:
- events simply listed or placed side by side, even if one seems to explain the other: "The strike continues and all Chinese have left Shameen."
- sequence alone: "After this", "then", "when"
- a causal verb with no named cause: "they were prevented from doing so", "the hotel was compelled to hire staff"
- predictions and conditionals about the future: "will probably lead to", "if these measures were adopted"
- denied links: "had no connection with", "was not the cause of"

If "this" or "these" refers to the cause or effect, extract the claim only if the sentence just before names it, and make the quote cover both sentences.

Return one item per claim, with the fields in this order:
reasoning: one or two sentences naming the words that state the link and which way the causation runs, before anything else.
quote: copied character for character from the text, the shortest span showing the claim.
cause: a short cleaned-up phrase, with OCR errors fixed and pronouns replaced by what they refer to.
effect: a short cleaned-up phrase, in the same style.
Do not use outside knowledge. If there are no such claims return an empty list.
```

### B.2 Causal-link check

```text
You check one causal claim taken from a 1925 newspaper. Decide whether the quote itself directly and clearly states that the cause brought about the effect.

KEEP if the quote has any of these:
- a stated reason or result (because, due to, owing to, in view of, since, as a result of, in consequence of, the cause of)
- a named cause with a causal verb (forced)
- a protest, reply, appeal or demand about the cause. No causal word is needed: "protested regarding the firing" and "appealed to the Government to abolish the tax" both count, and the thing it is about is the cause.
- an action taken against a named threat
- a reason a speaker gives to justify an action
- "had X happened, Y would have followed" about real past events
Hedges such as "it is said" are fine. "This" is fine if the quote also names what it refers to.

REJECT if any of these apply:
- sequence only: the only link is "after this", "then", "when"
- the two events are only placed side by side
- a causal verb with no cause named in the quote: "were prevented", "was compelled"
- a prediction or conditional about the future: "will probably lead to", "if these measures were adopted"
- the quote denies the link: "no connection", "nothing to do with", "not the cause of"
- the cause or effect is not actually what the quote says

reasoning comes first: name the words that link cause and effect, and say which rule applies. Then give keep as true or false.
```

### B.3 Rewriting causes and effects

```text
You describe events from a 1925 China Mail (Hongkong) newspaper article, so that the same event can be recognised across different reports. OCR errors are expected.

You are given an article and one causal claim from it. Write one sentence for the cause and one for the effect.

Each sentence must:
- say who did what, and where, so it can be understood without the article. If it is a condition, not an event, such as low wages or financial depression, describe the condition and do not invent an actor
- describe only that one event: the cause sentence must not mention the effect, and the effect sentence must not mention the cause
- keep named people, ships and organisations, then end with a short general phrase of up to 4 words saying what kind of event it is, as in "The President McKinley and the Oostkerk skip their usual call at Hongkong, a shipping disruption."
- state the event plainly, leaving out hedges and speakers such as "it is reported" or "he said"
- cover both parts in the one sentence if the cause or effect has two parts
- use the paper's 1925 names, such as Canton and Shameen, and correct obvious OCR errors
- use plain present tense, with no dates
- be about 8 to 25 words

Describe what really happened, never a hypothetical. If the claim is a counterfactual ("had X happened, Y would have followed"), reverse both sides into the real events: the cause is that X did not happen, and the effect is that Y did not happen. The other form works the opposite way: in "had it not been for X, Y would have followed", X did happen and Y did not.

Use only what the article says. Do not use outside knowledge. If the article doesn't say who or where, leave that detail out and do not guess. If "the strike" is not identified, write "a strike".

Return these fields in this order:
reasoning: one or two sentences, before anything else. Say whether the claim is a counterfactual and what really happened, and what the article states about who and where.
cause_place: where the cause happens, as one short name such as Hongkong, Canton, Shanghai or Hankow. Use "unknown" if the article doesn't make it clear.
cause_description: the sentence for the cause.
effect_place: where the effect happens, in the same form.
effect_description: the sentence for the effect.
```
