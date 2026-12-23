# Methods

## 1. Design

This study asks which causes of the Hongkong strike of 1925–26 appeared in the *China Mail*, a British-owned Hongkong daily, and how often. It tests six candidate causes:

- **H1, Anti-foreign sentiment:** nationalist anger, resentment of foreign privilege and unequal treaties, discrimination (including unequal pay for Chinese and foreign workers), or sympathy with compatriots in Shanghai.
- **H2, Working conditions:** lack of labour laws, low wages and long hours, or the cost of living.
- **H3, Shootings:** the shootings at Shaji (Canton) and in Shanghai.
- **H4, Canton support:** the Canton authorities ordering the strike, or sustaining it with pay, food, housing, transport and pickets.
- **H5, Communist agitators:** Bolshevik or Communist agitators, or Soviet agents and propaganda.
- **H6, Intimidation:** workers being forced out by threats, coercion or secret societies.

Each hypothesis is that the newspaper printed statements attributing the strike to that cause. Hypotheses are assessed first by whether such statements occur, and then by how often they occur relative to the others. The unit of analysis is the *causal claim*: a passage stating that one thing brought about another. The method records what was said to have caused the strike, not what did cause it.

The overall design follows Tan et al. (2023), who build causal knowledge graphs from news in two steps: extracting cause–effect relations from text, then grouping causes and effects by meaning so that differently worded reports meet at the same node. We differ in the second step. Tan et al. let topics emerge by clustering; we assign each claim to one of the six categories fixed in advance, because the aim is to test named explanations. Figure 1 shows the pipeline.

```mermaid
flowchart TD
    A["Page scans<br/>3,592 pages"] --> B["Fast OCR and keyword scoring"]
    B --> C["High-quality OCR<br/>806 pages"]
    C --> D["Article reconstruction<br/>11,354 news articles"]
    D --> E["Keyword selection<br/>2,439 articles"]
    E --> F["Claim extraction<br/>2,089 claims proposed"]
    F --> G["Automatic checks<br/>1,578 claims kept"]
    G --> H["Recording where each effect took place"]
    H --> I["Matching each claim to its nearest anchor sentence"]
    I --> J["Seven-node graph<br/>41 strike claims"]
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

## 7. Recording places

The newspaper reported strikes in many cities, so each claim needs a location. The same model read each claim in the context of its article and recorded where the cause and the effect took place, or "unknown" if the article did not make this clear. Only the place of the effect is used below. In the same step the model also rewrote each cause and effect as a self-contained sentence. These sentences are shown in the interactive graph as a reading aid, and play no part in the classification.

## 8. Classifying claims by cause

Claims were assigned to categories by similarity of meaning. An *embedding* model turns a text into a list of numbers, a vector, so that texts with similar meanings have vectors pointing in similar directions. *Cosine similarity* measures how closely two vectors **a** and **b** align, with 1 meaning the same direction:

> cos(**a**, **b**) = (**a** · **b**) / (‖**a**‖ ‖**b**‖)

We used qwen3-embedding (8 billion parameters), run on a local computer.

**Anchor sentences.** Claims were compared with a fixed list of 35 *anchor sentences* (Appendix A), of two kinds:

- *Category anchors* (19): two to six for each cause. Each states a complete claim, giving both the outcome and its reason, such as "Hongkong workers struck on orders from Canton".
- *Contrast anchors* (16): statements easily confused with a cause of this strike, covering strikes elsewhere, consequences of the strike, and its ending. An example is "Strikers returned to Hongkong because work was offered".

A similar approach is used by Schmidt et al. (2025), who map topics in economic news to predefined anchor terms by cosine similarity. They then correct the mapping by hand; we did not.

**What is compared.** Each claim was written out as one text, containing the effect, the cause, the place of the effect and the quotation (up to 500 characters):

> [effect] because of [cause]. Place: [place]. Quote: [quotation]

The whole claim is used, not the cause alone, because the same cause may be given for many events, and only the full statement shows whether it concerns this strike.

**The rule.** Each claim was matched to its single nearest anchor sentence. It was assigned to that anchor's category if three conditions held:

1. the nearest anchor was a category anchor, not a contrast anchor;
2. the similarity was at least 0.72;
3. the effect was placed in Hongkong, Canton, elsewhere in South China (such as Macao or Swatow) or simply "China", or had no known place. Effects placed in Shanghai or in northern or central cities such as Peking and Hankow were excluded. Unknown places were allowed because articles about the local strike often do not name its location.

All other claims were dropped. One rule therefore settles both whether a claim concerns the strike and which cause it gives.

**Setting the anchors and the cut-off.** The categories were drawn from the historical literature. The anchor wording, the list of accepted places and the 0.72 cut-off were then tuned on this corpus, by comparing results with a reading of the claims described in section 10. They were therefore not fixed independently of the data.

Table 1 follows one claim through the process.

| Stage | Content |
|---|---|
| Source | *China Mail*, 30 July 1925, p. 4 |
| Quotation | "the strike was caused by intimidation carried out by a small section of the labouring community" |
| Extracted cause → effect | intimidation carried out by a small section of the labouring community → strike |
| Place of effect | Unknown, so allowed |
| Text compared | "strike because of intimidation carried out by a small section of the labouring community. Place: unknown. Quote: the strike was caused by …" |
| Nearest anchor | An Intimidation anchor, similarity 0.74 (cut-off 0.72) |
| Next nearest groups | Contrast anchors, 0.70; Communist agitators, 0.65 |
| Result | Adds one to the arrow from Intimidation to the strike |

*Table 1. One claim from print to graph.*

## 9. The graph

The result is a directed graph with seven nodes: the six causes and the Hongkong strike (Figure 2). An arrow runs from a cause to the strike if at least one claim asserts that link. Following Tan et al. (2023), arrows are weighted by the number of supporting statements. They count sentences; we count claims. Formally, the weight of the arrow from cause *k* is:

> w(k) = number of claims assigned to category *k*

Of the 1,578 claims, 41 were assigned to one of the six causes. In the interactive version of the graph, selecting an arrow shows the quotations behind it.

![Seven-node graph of the causes of the Hongkong strike](strike_causes_graph_simple.png)

*Figure 2. The graph at the default settings. Arrow thickness increases with the number of claims (n). A cause with no claims has no arrow.*

## 10. Checking the method

**Sensitivity.** The cut-off is a matter of judgement, so counts were repeated with a looser (0.70) and a tighter (0.74) one. They were also repeated under a stricter place rule, admitting only effects explicitly located in Hongkong or Canton. Table 2 gives the results.

| Cause | 0.70, broad | 0.70, strict | **0.72, broad** | 0.72, strict | 0.74, broad | 0.74, strict |
|---|---:|---:|---:|---:|---:|---:|
| Anti-foreign sentiment | 2 | 1 | **0** | 0 | 0 | 0 |
| Working conditions | 1 | 1 | **1** | 1 | 1 | 1 |
| Shootings | 1 | 1 | **1** | 1 | 1 | 1 |
| Canton support | 27 | 25 | **22** | 20 | 15 | 14 |
| Communist agitators | 8 | 4 | **4** | 3 | 4 | 3 |
| Intimidation | 19 | 11 | **13** | 7 | 9 | 7 |
| Total | 58 | 43 | **41** | 32 | 30 | 26 |

*Table 2. Claims per cause under each setting. "Broad" is the place rule in section 8; "strict" requires Hongkong or Canton to be named. The default is in bold.*

**Comparison with a reading of the claims.** The labels were compared with a separate coding made by a larger language model (Claude, **[version]**), working from the cause, effect and quotation without seeing the labels. It read the 446 claims most likely to concern the strike, chosen by a similarity search and strike keywords. It judged 48 to be about the causes of this strike, 39 of them giving one of the six. Another 24 were ambiguous and were not scored. Claims outside the 446 were assumed not to concern the strike. Where a claim fitted two categories, either was accepted.

Four of the method's 41 labels fell on ambiguous claims. Of the other 37, 27 agreed with the reading, so 27 of the 39 claims were found. Of the ten that disagreed, nine were given to claims the reading did not count as being about this strike, and one to a claim whose cause fitted none of the six categories. The single claim under Working conditions is among the nine: it concerns tenants withholding rent.

This comparison flatters the method, because its anchors and cut-off were tuned on the same reading. Two further comparisons were made:

- *Cross-validation:* the cut-off was chosen on four-fifths of the articles and applied to the remaining fifth, in turn. The F1 score, which balances the share of labels that are right against the share of claims found, was unchanged at 0.71. The anchors were still those tuned on the full set.
- *A later period:* on 1,565 claims from May to November 1926, taken from an earlier extraction run, only 6 of the 22 labels assigned agreed; there were 17 claims to be found. These claims were not used to set the anchors or cut-off, but they were consulted several times while methods were being compared, so they are not a fully independent test. That coding, also made by Claude, was designed for slightly different questions.

These figures measure agreement between two automated readings, not accuracy against a human judgement.

**Hand check.** **[To complete: which claims were checked against the printed text, criteria, number checked, share judged correct.]**

## 11. Limitations

- **Coverage.** The corpus is one newspaper, and mostly pages dense in strike vocabulary. Brief mentions on other pages are under-represented.
- **Explicit claims only.** Causes that were implied, or suggested by placing reports side by side, are not counted.
- **Denials.** The method does not record denials, and can misread them. On 28 July 1925 the paper reported a meeting's protest against the suggestion "that troubles here and in China are due to bad labour conditions in the Far East". The pipeline stored the rejected explanation as a claim. It was dropped from the graph only because a contrast anchor happened to be nearest, and similar cases may have been counted.
- **Who is speaking.** The graph does not distinguish the paper's own voice from those it quotes, so counts show what it printed, not what its editors believed.
- **Deciding what concerns this strike.** This is the main source of error. Some claims about other events are let in, and claims that never name the strike ("the present trouble") are easily missed. A cause with no claims was not found by the method, which does not prove that it was never printed.
- **Only six causes.** There is no "other" category. A claim giving a different cause of the strike is dropped, or occasionally drawn to the nearest of the six. The 41 claims are therefore not a count of every explanation the paper printed.
- **Overlapping categories.** Similarity captures topic better than exact meaning, and each claim is given only one cause. Intimidation by pickets from Canton, for example, lies between H4 and H6. No minimum lead over the second-nearest anchor is required, so some assignments are close calls.
- **Tuning.** The anchors and cut-off were fitted to this corpus. Agreement was much lower on the later period, so the method should not be applied beyond April 1926 without further work.
- **Small numbers.** Only 41 claims were assigned, so small differences between arrows should be read with caution.

## References

Schmidt, Tobias, Kai-Robin Lange, Matthias Reccius, Henrik Müller, Michael Roos, and Carsten Jentsch. 2025. "Identifying Economic Narratives in Large Text Corpora: An Integrated Approach Using Large Language Models." arXiv:2506.15041.

Tan, Fiona Anting, Debdeep Paul, Sahim Yamaura, Koji Miura, and See-Kiong Ng. 2023. "Constructing and Interpreting Causal Knowledge Graphs from News." arXiv:2305.09359.

## Appendix A. Anchor sentences

Place names follow the newspaper's spelling ("Shakee" for Shaji).

### A.1 Category anchors

**H1 Anti-foreign sentiment**

- The Hongkong strike was caused by Chinese patriotic anger against foreigners.
- Hongkong was boycotted out of resentment of foreign privilege and unequal treaties.
- Hongkong workers struck because Chinese are discriminated against and paid less than foreigners.

**H2 Working conditions**

- The Hongkong strike was caused by bad labour conditions, low wages and long hours.
- Hongkong workers struck because of high rents and the cost of living.

**H3 Shootings**

- The Hongkong strike and boycott were caused by the shooting of Chinese in Shanghai on May 30.
- The Hongkong strike and boycott were caused by the shooting at Shakee and Shameen on June 23.
- A union called a general strike in Hongkong because of the deaths in Shanghai.

**H4 Canton support**

- Hongkong workers struck on orders from Canton.
- The boycott of Hongkong continues because the Canton Government supports it.
- The strike and boycott continue because the Canton Government does not suppress the pickets.
- Strike pickets at Canton enforce the boycott and stop strikers returning to Hongkong.
- Canton is responsible for the trouble in Hongkong and is trying to ruin the Colony.
- Trade between Hongkong and Canton is stopped by order of the Canton authorities.

**H5 Communist agitators**

- The Hongkong strike was instigated by Bolshevik agitators and Communist intrigue.
- The boycott of Hongkong is the work of Soviet Russian influence and the Reds.

**H6 Intimidation**

- Workers in Hongkong left their work because they were intimidated and threatened.
- The strike and boycott continue only because people are terrorised.
- Crews left their ships because of intimidation by the Seamen's Union.

### A.2 Contrast anchors

- The strike ended because of negotiations or lack of funds.
- Strikers returned to Hongkong because work was offered.
- The strike caused heavy losses to trade.
- Ships did not sail because of the strike.
- Newspaper delivery is uncertain because of the strike.
- New workers replaced the strikers in Hongkong.
- A strike in Shanghai was caused by students and agitators.
- A strike of British seamen was caused by a wage cut.
- A strike in Britain, Australia, France or India over wages.
- Strikers were killed or arrested after a clash.
- Pickets seized cargo at Canton.
- Disturbances in China were caused by civil war.
- A man was sentenced to hard labour for an offence.
- Workers stopped work because of the strike.
- The strikes in Hongkong caused a difficult situation.
- Rents are high because of building costs.

### A.3 Instruction given to the embedding model

> Given a causal claim from a 1925 Hongkong newspaper, retrieve the sentence that states the same outcome and the same reason.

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
