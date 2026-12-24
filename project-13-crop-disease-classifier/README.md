# OkoScan: cassava and maize leaf check that works offline

OkoScan looks at a photo of one cassava or maize leaf and says what is wrong with it. It is built for cheap Android phones in places with no data. The two problems it cares about most are **cassava mosaic disease (CMD)** and **fall armyworm (FAW)** on maize. It also knows three other cassava diseases, two maize leaf diseases and healthy leaves of both crops. Each answer comes with simple advice in English or Nigerian Pidgin.

"Oko" means farm in Yoruba.

![OkoScan website](docs/screenshot.png)

## What is in this folder

| Part | What it is |
|---|---|
| `training/okoscan_training.ipynb` | Google Colab notebook that downloads the photos, trains three models, tests them and exports the phone model |
| `results/` | What the notebook produced: models, scores, confusion matrices, Grad-CAM pictures, example photos |
| `web/` | Offline website (installable) that runs the model in the browser |
| `app/` | Flutter Android app that runs the 8-bit model on the phone |
| `okoscan/` | Python tools: a command-line checker and the script that prepares the website and app |
| `experiments/` | Extra analysis of the test results and the figures |
| `shared/advice.json` | The advice for each result in English and Pidgin, used by the website and the app |

## Data

| Crop | Source | Classes | Photos |
|---|---|---|---|
| Cassava | iCassava 2019, Makerere AI Lab and NaCRRI, Uganda | mosaic (CMD), brown streak (CBSD), bacterial blight (CBB), green mottle (CGM), healthy | 9,430 |
| Maize | MLD maize leaf dataset, Mendeley Data, CC BY 4.0 | fall armyworm (FAW), leaf blight, gray leaf spot, healthy | 1,996 |

Cassava uses the dataset's own train, validation and test split. Maize is split 70/15/15 by class with a fixed seed. The test set has 2,287 photos that the models never saw during training.

## How it works

1. **Photo.** The photo is resized to 224 by 224 pixels, the same way the training photos were.
2. **Quality check.** Brightness, sharpness (variance of the Laplacian) and the share of green pixels are measured. Dark, bright, blurry or not-leafy photos get a warning.
3. **Model.** MobileNetV3-Small, pretrained on ImageNet, with a new 9-class head. It was trained in two stages: 5 epochs with the backbone frozen, then up to 10 epochs fine-tuning the top 40% of layers at a lower learning rate. Class weights balance the classes and label smoothing (0.1) keeps the scores from being overconfident. Training used flips, rotation, zoom, contrast and brightness changes.
4. **Crop hint.** If the user says which crop it is, the scores of the other crop are set to zero and the rest are scaled back to 100%.
5. **Not sure.** If the top score is below 50%, OkoScan says "Not sure" and asks for a clearer photo instead of guessing.
6. **Advice.** What it is, what to do now and how to prevent it. Cassava brown streak disease has not been confirmed in Nigeria, so that result tells the farmer to report it for testing.

## Results

Test set, 2,287 photos.

| Model | Parameters | Accuracy | Macro F1 | CMD found (recall) | FAW found (recall) |
|---|---|---|---|---|---|
| **MobileNetV3-Small** | 0.94 M | **81.3%** | **82.5%** | **94.7%** | **96.2%** |
| MobileNetV2 | 2.27 M | 81.2% | 82.2% | 93.6% | 89.9% |
| Small CNN from scratch | 0.84 M | 50.3% | 36.0% | 98.5% | 38.0% |

Transfer learning makes the difference: the small CNN trained from scratch only learned to call most cassava photos "mosaic". MobileNetV3-Small matches MobileNetV2 with less than half the parameters.

Per class (MobileNetV3-Small):

| Class | Precision | Recall | F1 |
|---|---|---|---|
| Cassava mosaic (CMD) | 85.7% | 94.7% | 90.0% |
| Cassava brown streak | 93.7% | 55.9% | 70.0% |
| Cassava bacterial blight | 47.4% | 69.7% | 56.4% |
| Cassava green mottle | 83.2% | 69.0% | 75.4% |
| Healthy cassava | 54.5% | 91.4% | 68.3% |
| Fall armyworm (FAW) | 93.8% | 96.2% | 95.0% |
| Maize leaf blight | 89.6% | 93.2% | 91.4% |
| Gray leaf spot | 98.8% | 95.2% | 97.0% |
| Healthy maize | 100.0% | 98.5% | 99.2% |

The model never mixed up the two crops in practice (99.95% crop accuracy). Most mistakes are between cassava diseases, mainly brown streak photos called bacterial blight or mosaic.

**Phone model.**

| Format | Size | Accuracy | Time per photo (one CPU thread, Colab) |
|---|---|---|---|
| float32 | 3.6 MB | 81.3% | 2.7 ms |
| float16 | 1.9 MB | 81.3% | 2.8 ms |
| 8-bit weights (used in the app) | 1.1 MB | 80.0% | 6.0 ms |

Full integer quantisation failed to run with the hard-swish layers of MobileNetV3, so the app uses 8-bit weights with float activations (dynamic range quantisation). The website uses a 2 MB float16 TensorFlow.js model and took about 120 to 170 ms per photo in a laptop browser.

**"Not sure" threshold.** At 50%, OkoScan answers 85% of test photos, and 87.1% of those answers are right. Raising the threshold to 70% gives 92.4% right on 63% of photos. See `experiments/figures/fig_threshold.png`.

**Bad photos.** Accuracy on the test set after each change: rotated 90 degrees 80.1%, brighter 76.4%, blurred 72.4%, darker 70.5%, heavy JPEG compression 66.8%, strong noise 50.1%. This is why the quality check warns about dark and blurry photos.

**Calibration.** Expected calibration error is 0.079. The model is a little underconfident: photos scored 50 to 60% were right 70% of the time.

## Usage

```bash
pip install -r requirements.txt
pytest -v
python -m okoscan.predict leaf.jpg
python -m okoscan.predict leaf.jpg --crop maize
python experiments/analyse.py
```

To retrain, open `training/okoscan_training.ipynb` in Google Colab with a T4 GPU and run all cells (about an hour). Unzip the `okoscan_results.zip` it downloads into `results/`, then run:

```bash
pip install tensorflowjs
python -m okoscan.export_web
```

This converts the model for the website, splits the hard-swish layers into plain operations so they run on every TensorFlow.js backend, copies the 8-bit model and advice into the app and writes the offline service worker.

## Website

```bash
cd web && python3 -m http.server 8000
```

Open http://localhost:8000. After the first visit it works with no internet, and the browser can install it as an app. To deploy on Vercel, set the root directory to `project-13-crop-disease-classifier/web`.

## Android app

```bash
cd app
./setup_android.sh
flutter run
flutter build apk --release
```

`setup_android.sh` creates the Android folder, sets the minimum Android version to 8.0 (API 26), names the app and makes the launcher icon. The APK ends up in `app/build/app/outputs/flutter-apk/`.

## Tests

`pytest` checks that the labels and advice match across the website, app and model, that both languages are complete, that the model returns 9 probabilities, that the crop hint and quality checks work, and that the website model and the phone model agree on the example photos (this part needs Node.js).

## Limits

- The photos come from Uganda (cassava) and Bangladesh (maize), not Nigeria. Field photos from Nigerian farms may look different.
- Brown streak and bacterial blight are the weakest classes. Brown streak is found only 56% of the time.
- One leaf per photo. It does not count or locate pests.
- Healthy cassava has few training photos (316), so some sick leaves are called healthy and some healthy ones are flagged.
- It is a guide, not a lab test.

## Sources

- Mwebaze, E., Gebru, T., Frome, A., Nsumba, S., and Tusubira, J. (2019). iCassava 2019 fine-grained visual categorization challenge. arXiv:1908.02900.
- MLD maize leaf disease dataset. Mendeley Data, doi 10.17632/3myfctrgk3.1.
- Howard, A. et al. (2019). Searching for MobileNetV3. ICCV.
- Sandler, M. et al. (2018). MobileNetV2: Inverted residuals and linear bottlenecks. CVPR.
- Selvaraju, R. et al. (2017). Grad-CAM: Visual explanations from deep networks via gradient-based localization. ICCV.
- FAO (2018). Integrated management of the fall armyworm on maize: a guide for farmer field schools in Africa.
- IITA guidance on cassava mosaic disease and clean planting material.
