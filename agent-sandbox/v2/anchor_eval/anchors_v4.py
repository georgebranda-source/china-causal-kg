"""v3 plus one round of additions, prompted only by errors on the v2 (dev) claims."""
import copy
from anchors_v3 import CAUSE, CAUSE_NONE, EFFECT, EFFECT_NONE, PAIR, PAIR_NONE
CAUSE, EFFECT, PAIR = map(copy.deepcopy, (CAUSE, EFFECT, PAIR))
EFFECT["STRIKE"] += ["A union decides to call a general strike in Hongkong.", "Ferry and steamer crews stop work.",
                     "Canton stops trade with Hongkong."]
EFFECT_NONE = EFFECT_NONE + ["A difficult situation needs relief."]
PAIR["CS"] += ["Canton is responsible for the trouble in Hongkong and is trying to ruin the Colony.",
               "Trade between Hongkong and Canton is stopped by order of the Canton authorities."]
PAIR["SH"] += ["A union called a general strike in Hongkong because of the deaths in Shanghai."]
PAIR["IN"] += ["Crews left their ships because of intimidation by the Seamen's Union."]
PAIR_NONE = PAIR_NONE + ["The strikes in Hongkong caused a difficult situation.", "Rents are high because of building costs."]
CAUSE_STRIKE = ["The strike.", "The strikes in Hongkong.", "The boycott.", "The strike and boycott."]
