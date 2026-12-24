# Fever Check: clinic diagnosis assistant

An explainable assistant for primary health centres (PHCs). A health worker ticks the patient's symptoms, and Fever Check says whether the fever looks like malaria, typhoid or Lassa fever, shows why, and lists what to do next: treat at the clinic, run a test, or refer now.

![Fever Check website](docs/screenshot.png)

## The problem

Many rural PHCs have no doctor. Most fevers get treated as malaria without a test. Typhoid is often "confirmed" with the Widal test, which is unreliable. Lassa fever looks like malaria in its first days, so cases are missed and health workers get infected. Fever Check puts the national rules in front of the health worker and makes every answer traceable to a rule.

## How it works

1. **Facts.** Ticks, numbers and test results become propositional facts (`temp_38_plus`, `fever_3_to_21_days`, `rdt_negative`, ...). Thresholds live in the knowledge base.
2. **Rules.** The rules in `kb/knowledge.json` are definite (Horn) clauses. A rule with an OR in it is split into several clauses. Forward chaining (AIMA Fig. 7.15) derives everything that follows from the facts.
3. **Proof.** Backward chaining rebuilds the proof tree for the final answer, which becomes the "Why" list. For the illnesses that were not chosen, the assistant shows which premises are still missing.
4. **Knowledge graph.** Diseases, signs, exposures and tests are stored as triples (`lassa_fever has_sign vomiting`, `lassa_fever is_a viral_haemorrhagic_fever`). Rule R3 and R13 read their list of signs from the graph, so adding a sign to the graph updates the rule.
5. **Plan.** The next steps are planned with STRIPS actions (preconditions, add and delete lists) and breadth-first search. The planner makes sure gloves come before isolation, notifying the LGA surveillance officer comes before transfer, and the first artesunate dose comes before the patient leaves. The domain is also written out as PDDL in `kb/domain.pddl`.

When several outcomes fire, the safest wins: refer, then test, then treat.

## Rule sources

| Code | Source |
|------|--------|
| NCDC | Nigeria Centre for Disease Control, National Guidelines for Lassa Fever Case Management (2018): suspected case is fever of 38 °C or more for 3 to 21 days with vomiting, diarrhoea, sore throat, muscle pain, weakness, abnormal bleeding or stomach pain, and the LGA DSNO must be notified |
| NMEP | National Malaria Elimination Programme treatment guidelines: danger signs, severe malaria, pre-referral treatment |
| WHO-M | WHO malaria guidelines: confirm every suspected case with RDT or microscopy before treatment |
| WHO-T | WHO typhoid guidance: blood culture is the reference test, the Widal test is not recommended |

## Usage

```bash
pip install -r requirements.txt
pytest -v
python experiments/run_cases.py
python experiments/synthetic.py
python -m fevercheck --days 6 --temp 38.9 --rdt negative --antimalarial no vomiting bleeding rats_exposure
python -m fevercheck --pddl
```

`run_cases.py` runs the 20 test patients in `experiments/cases.json`, writes `experiments/results.csv` and compares Fever Check with treating every fever as malaria.

| | Matches the expected outcome | Refer cases caught |
|---|---|---|
| Fever Check | 20 / 20 | 9 / 9 |
| Treat every fever as malaria | 2 / 20 | 0 / 9 |

`synthetic.py` runs 1,000 random patients to check that forward and backward chaining always agree, to time the engine, and to see how many extra Lassa referrals there would be if the exposure condition in rule R5 were dropped (477 instead of 329).

The expected outcomes in `cases.json` were written from the guidelines, not from real patient records, so this shows that the rules do what the guidelines say. It is not a clinical accuracy figure.

## Website

`web/` is a static site. The browser runs the same engine (`web/js/engine.js`) on a copy of the knowledge base, so nothing is sent to a server. A test checks that the Python and JavaScript engines give the same answers on 220 patients.

```bash
python -m fevercheck.export_web   # after changing kb/knowledge.json
cd web && python3 -m http.server 8000
```

Then open http://localhost:8000. To deploy on Vercel, import the repository and set the root directory to `project-05-clinic-diagnosis/web`.

## Structure

```
kb/
  knowledge.json   facts, thresholds, rules, knowledge graph, actions, decisions
  domain.pddl      planning domain (generated)
fevercheck/
  kb.py            loads the knowledge base, turns rules into Horn clauses
  logic.py         forward chaining, backward chaining, missing premises
  planner.py       STRIPS planner and PDDL writer
  assess.py        patient form to answer, proof and plan
  cli.py           command line
  export_web.py    copies the knowledge base into the website
experiments/
  cases.json       20 test patients
  run_cases.py
  synthetic.py     1,000 random patients, timing, rule ablation
tests/
  test_fevercheck.py
  parity.js        runs the website engine for the parity test
web/               static website
```

## Limits

- A study project, not a medical device. It does not replace a doctor or a lab test.
- It only knows three illnesses. A fever from pneumonia, meningitis or another cause ends at "look for another cause".
- The rules are yes or no. Fever Check does not give probabilities.
- Doses are not given. The plan points to the national guideline.
