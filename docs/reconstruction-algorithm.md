# Reconstruction algorithm

The reference implementation scores candidates with semantic similarity, lexical/context overlap, utility, and recency. The structured critic identifies similarities, differences, contradictions, unsafe assumptions, and negative-transfer risks. A candidate with a rule mismatch is adapted; a candidate with insufficient overlap is rejected. The reconstructor carries forward only reusable principles and explicitly derives current constraints from the live observation.
