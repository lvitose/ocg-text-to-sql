# Campaign aggregate — 39 runs (labels starting with 'p')

## Accuracy and cost per part / system / tier

| Part | System | Tier | Iters | EX per iter | EX mean ± sd | EX majority | strict EX | tok/q | prompt | output | thinking* | decomp | s/q | attempts | tools |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| p1a | Agent (seed v3 + tools v1) | OCG-14 | 3 | 87.8/87.8/89.8 | 88.4 ± 1.2 | 89.8 | 82.3 | 22,920 | 21161 | 567 | 1193 | 2590 | 18.1 | 1.14 | 3.9 |
| p1a | Agent (seed v3 + tools v1) | OCG-24 | 3 | 85.6/87.8/88.9 | 87.4 ± 1.7 | 91.1 | 81.9 | 20,868 | 19411 | 491 | 966 | 2680 | 13.8 | 1.05 | 3.7 |
| p1a | Agent (seed v3 + tools v1) | OCG-32 | 3 | 88.3/84.2/84.2 | 85.6 ± 2.4 | 87.5 | 78.3 | 22,423 | 20860 | 529 | 1034 | 2621 | 14.9 | 1.12 | 3.7 |
| p1a | Baseline full-info | OCG-14 | 3 | 93.9/98.0/93.9 | 95.2 ± 2.4 | 98.0 | 82.3 | 33,259 | 31192 | 425 | 1643 |  | 9.9 | 1.14 |  |
| p1a | Baseline full-info | OCG-24 | 3 | 85.6/85.6/81.1 | 84.1 ± 2.6 | 83.3 | 72.6 | 49,699 | 47742 | 401 | 1555 |  | 9.3 | 1.09 |  |
| p1a | Baseline full-info | OCG-32 | 3 | 85.8/85.0/85.0 | 85.3 ± 0.5 | 85.0 | 68.6 | 67,330 | 65442 | 381 | 1508 |  | 9.1 | 1.07 |  |
| p1c | Agent (seed v3 + tools v1) | OCG-24 | 3 | 81.6/83.7/89.8 | 85.0 ± 4.2 | 87.8 | 78.2 | 22,753 | 21116 | 537 | 1100 | 2711 | 14.2 | 1.11 | 4.0 |
| p1c | Agent (seed v3 + tools v1) | OCG-32 | 3 | 91.8/91.8/89.8 | 91.2 ± 1.2 | 93.9 | 83.7 | 23,770 | 22186 | 528 | 1055 | 2655 | 15.4 | 1.11 | 3.8 |
| p1c | Baseline full-info | OCG-24 | 3 | 91.8/93.9/91.8 | 92.5 ± 1.2 | 93.9 | 76.2 | 49,304 | 47270 | 412 | 1622 |  | 9.7 | 1.08 |  |
| p1c | Baseline full-info | OCG-32 | 3 | 98.0/95.9/85.7 | 93.2 ± 6.6 | 93.9 | 76.9 | 66,819 | 65008 | 385 | 1426 |  | 9.0 | 1.07 |  |
| p2 | Agent no-seed | OCG-14 | 3 | 81.6/85.7/79.6 | 82.3 ± 3.1 | 83.7 | 76.2 | 26,829 | 24898 | 646 | 1285 | 0 | 18.5 | 1.22 | 6.1 |
| p2 | Agent no-seed | OCG-24 | 3 | 81.1/80.0/80.0 | 80.4 ± 0.6 | 82.2 | 73.3 | 27,909 | 26002 | 599 | 1308 | 0 | 23.9 | 1.16 | 5.5 |
| p2 | Agent no-seed | OCG-32 | 3 | 75.0/80.8/76.7 | 77.5 ± 3.0 | 81.7 | 69.2 | 29,290 | 27508 | 567 | 1215 | 0 | 23.1 | 1.11 | 6.2 |

*thinking = total − prompt − output (SDK 0.8.6 does not expose thoughts_token_count separately).

## McNemar (majority vote over iterations, exact two-sided)

| Part | Tier | Comparison | A pass / B fail (b) | A fail / B pass (c) | p |
|---|---|---|---|---|---|
| p1a | OCG-14 | agent vs Baseline full-info (n=49) | 0 | 4 | 0.125 |
| p1a | OCG-24 | agent vs Baseline full-info (n=90) | 9 | 2 | 0.065 |
| p1a | OCG-32 | agent vs Baseline full-info (n=120) | 8 | 5 | 0.581 |
| p1c | OCG-24 | agent vs Baseline full-info (n=49) | 1 | 4 | 0.375 |
| p1c | OCG-32 | agent vs Baseline full-info (n=49) | 2 | 2 | 1.000 |

## Part 1C — same OCG-14 questions across tiers (tokens/q, EX)

| System | OCG-14 | OCG-24 | OCG-32 | growth 32/14 |
|---|---|---|---|---|
| Agent (seed v3 + tools v1) | 22,920 tok, 88.4% | 22,753 tok, 85.0% | 23,770 tok, 91.2% | 1.04 |
| Baseline full-info | 33,259 tok, 95.2% | 49,304 tok, 92.5% | 66,819 tok, 93.2% | 2.01 |

## Run provenance

- p1a agent OCG-14 iter1: run_20260914_102317_p1a_agent_ocg14_iter1.json | KG 33b9951b2978
- p1a agent OCG-14 iter2: run_20260914_120026_p1a_agent_ocg14_iter2.json | KG 33b9951b2978
- p1a agent OCG-14 iter3: run_20260914_143011_p1a_agent_ocg14_iter3.json | KG 33b9951b2978
- p1a agent OCG-24 iter1: run_20260914_104554_p1a_agent_ocg24_iter1.json | KG 44280e1b6fa4
- p1a agent OCG-24 iter2: run_20260914_122137_p1a_agent_ocg24_iter2.json | KG 44280e1b6fa4
- p1a agent OCG-24 iter3: run_20260914_144526_p1a_agent_ocg24_iter3.json | KG 44280e1b6fa4
- p1a agent OCG-32 iter1: run_20260913_141120_p1a_agent_ocg32_iter1.json | KG 0330333acdf1
- p1a agent OCG-32 iter2: run_20260914_124742_p1a_agent_ocg32_iter2.json | KG 0330333acdf1
- p1a agent OCG-32 iter3: run_20260914_150752_p1a_agent_ocg32_iter3.json | KG 0330333acdf1
- p1a bfull OCG-14 iter1: run_20260914_101719_p1a_bfull_ocg14_iter1.json | baseline full cap=5 complete<51 prompt 53696387c703 | KG 33b9951b2978
- p1a bfull OCG-14 iter2: run_20260914_110705_p1a_bfull_ocg14_iter2.json | baseline full cap=5 complete<51 prompt 53696387c703 | KG 33b9951b2978
- p1a bfull OCG-14 iter3: run_20260914_122211_p1a_bfull_ocg14_iter3.json | baseline full cap=5 complete<51 prompt 53696387c703 | KG 33b9951b2978
- p1a bfull OCG-24 iter1: run_20260914_103040_p1a_bfull_ocg24_iter1.json | baseline full cap=5 complete<51 prompt 5119470e98c1 | KG 44280e1b6fa4
- p1a bfull OCG-24 iter2: run_20260914_112115_p1a_bfull_ocg24_iter2.json | baseline full cap=5 complete<51 prompt 5119470e98c1 | KG 44280e1b6fa4
- p1a bfull OCG-24 iter3: run_20260914_123402_p1a_bfull_ocg24_iter3.json | baseline full cap=5 complete<51 prompt 5119470e98c1 | KG 44280e1b6fa4
- p1a bfull OCG-32 iter1: run_20260913_140126_p1a_bfull_ocg32_iter1.json | baseline full cap=5 complete<51 prompt 9a191b9c132d | KG 0330333acdf1
- p1a bfull OCG-32 iter2: run_20260914_114243_p1a_bfull_ocg32_iter2.json | baseline full cap=5 complete<51 prompt 9a191b9c132d | KG 0330333acdf1
- p1a bfull OCG-32 iter3: run_20260914_125247_p1a_bfull_ocg32_iter3.json | baseline full cap=5 complete<51 prompt 9a191b9c132d | KG 0330333acdf1
- p1c agent OCG-24 iter1: run_20260914_113142_p1c_agent_ocg24_sch14_iter1.json | KG 44280e1b6fa4
- p1c agent OCG-24 iter2: run_20260914_135119_p1c_agent_ocg24_sch14_iter2.json | KG 44280e1b6fa4
- p1c agent OCG-24 iter3: run_20260914_151643_p1c_agent_ocg24_sch14_iter3.json | KG 44280e1b6fa4
- p1c agent OCG-32 iter1: run_20260914_114509_p1c_agent_ocg32_sch14_iter1.json | KG 0330333acdf1
- p1c agent OCG-32 iter2: run_20260914_140232_p1c_agent_ocg32_sch14_iter2.json | KG 0330333acdf1
- p1c agent OCG-32 iter3: run_20260914_152549_p1c_agent_ocg32_sch14_iter3.json | KG 0330333acdf1
- p1c bfull OCG-24 iter1: run_20260914_104357_p1c_bfull_ocg24_sch14_iter1.json | baseline full cap=5 complete<51 prompt 5119470e98c1 | KG 44280e1b6fa4
- p1c bfull OCG-24 iter2: run_20260914_120245_p1c_bfull_ocg24_sch14_iter2.json | baseline full cap=5 complete<51 prompt 5119470e98c1 | KG 44280e1b6fa4
- p1c bfull OCG-24 iter3: run_20260914_130800_p1c_bfull_ocg24_sch14_iter3.json | baseline full cap=5 complete<51 prompt 5119470e98c1 | KG 44280e1b6fa4
- p1c bfull OCG-32 iter1: run_20260914_105555_p1c_bfull_ocg32_sch14_iter1.json | baseline full cap=5 complete<51 prompt 9a191b9c132d | KG 0330333acdf1
- p1c bfull OCG-32 iter2: run_20260914_121301_p1c_bfull_ocg32_sch14_iter2.json | baseline full cap=5 complete<51 prompt 9a191b9c132d | KG 0330333acdf1
- p1c bfull OCG-32 iter3: run_20260914_131713_p1c_bfull_ocg32_sch14_iter3.json | baseline full cap=5 complete<51 prompt 9a191b9c132d | KG 0330333acdf1
- p2 noseed OCG-14 iter1: run_20260914_101907_p2_noseed_ocg14_iter1.json | KG 33b9951b2978
- p2 noseed OCG-14 iter2: run_20260914_105653_p2_noseed_ocg14_iter2.json | KG 33b9951b2978
- p2 noseed OCG-14 iter3: run_20260914_114010_p2_noseed_ocg14_iter3.json | KG 33b9951b2978
- p2 noseed OCG-24 iter1: run_20260914_103054_p2_noseed_ocg24_iter1.json | KG 44280e1b6fa4
- p2 noseed OCG-24 iter2: run_20260914_111342_p2_noseed_ocg24_iter2.json | KG 44280e1b6fa4
- p2 noseed OCG-24 iter3: run_20260914_115622_p2_noseed_ocg24_iter3.json | KG 44280e1b6fa4
- p2 noseed OCG-32 iter1: run_20260914_104935_p2_noseed_ocg32_iter1.json | KG 0330333acdf1
- p2 noseed OCG-32 iter2: run_20260914_113428_p2_noseed_ocg32_iter2.json | KG 0330333acdf1
- p2 noseed OCG-32 iter3: run_20260914_121538_p2_noseed_ocg32_iter3.json | KG 0330333acdf1