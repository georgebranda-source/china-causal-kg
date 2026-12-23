# Six-category graph against the baseline (v2/out/graph; threshold 0.65, broad scope)

In scope: 73 before, 73 now; 0 entered, 0 left, 1 stayed but changed category.
Largest similarity difference on the four unchanged anchor groups: 0.000 (0 = embeddings reproduce exactly).

| baseline category | n before | new category | n now |
|---|---|---|---|
| 1a_red_agitators | 3 | communist_agitators | 3 |
| 1b_strikers_red | 0 | (dropped) | - |
| 2_canton_support | 11 | canton_support | 11 |
| 3T_shootings | 1 | shootings | 1 |
| 3M_patriotic_motive | 4 | anti_foreign | 5 |
| 4_working_conditions | 2 | working_conditions | 1 |
| C_intimidation | 7 | intimidation | 7 |
| other | 45 | other | 45 |
| total | 73 | | 73 |

## Entered the scope (0)


## Left the scope (0)


## Changed category (1)

- `97d5f9c1dad4612d` 1925-08-17, the Directors: 4_working_conditions -> anti_foreign; effect STRIKE -> STRIKE (strike sim 0.808)
  - Agitators cause unrest among the dock company's Chinese staff, a labour dispute. -> A strike has been in force amongst the dock company's Chinese staff for over six weeks, a work stoppage.
  - "That the former is caused by agitators is beyond question"
