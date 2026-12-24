# AI Principles Projects

A set of small AI projects, each built around a real problem in Nigeria. Every project lives in its own folder with its own code, data notes and README.

| # | Project | Area of AI | Status |
|---|---------|-----------|--------|
| 01 | [Danfo Router](project-01-commute-router/): fastest route from Ikorodu Garage to Maryland, Lagos, under rush-hour traffic, roadblocks and flooding | Informed search (A*, dynamically weighted A*) | Done. Live at [danfo-router.vercel.app](https://danfo-router.vercel.app) |
| 05 | [Fever Check](project-05-clinic-diagnosis/): explainable assistant for rural health centres that reasons from symptoms to likely conditions (malaria, typhoid, Lassa fever) and suggests referral or lab tests | Propositional logic (forward and backward chaining), knowledge graph, STRIPS/PDDL planning | Done |
| 09 | [Flood Watch](project-09-flood-early-warning/): ward-level flood risk for Lagos and Akure from rainfall, blocked drains, soil wetness and river levels, with the reason behind each number | Bayesian network (enumeration, variable elimination, likelihood weighting), soft evidence, Kalman filter | Done |
| 13 | [OkoScan](project-13-crop-disease-classifier/): detects cassava mosaic disease and fall armyworm damage from leaf photos, offline on low-end Android phones, with advice in English and Pidgin | Deep learning (MobileNetV3-Small transfer learning, 8-bit TFLite, TensorFlow.js), Grad-CAM | Done |
| 17 | [Scam SMS filter](project-17-scam-sms-filter/): flags BVN/NIN phishing messages written in Nigerian Pidgin and code-mixed English | Natural language processing | Planned |

## Project 01 at a glance

![Danfo Router website](project-01-commute-router/docs/screenshot.png)

## Layout

```
ai-principles-projects/
  project-01-commute-router/      route planner (Python + static website)
  project-05-clinic-diagnosis/    Fever Check rule engine (Python + static website)
  project-09-flood-early-warning/ Flood Watch Bayesian network (Python + static website)
  project-13-crop-disease-classifier/ OkoScan (training notebook, offline website, Flutter app)
  project-17-scam-sms-filter/
```

## Running a project

Each project has its own `requirements.txt` and instructions in its README. A virtual environment at the root works for all of them:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r project-01-commute-router/requirements.txt
```

## Data

Map data © OpenStreetMap contributors (ODbL). Other datasets are credited in each project's README.
