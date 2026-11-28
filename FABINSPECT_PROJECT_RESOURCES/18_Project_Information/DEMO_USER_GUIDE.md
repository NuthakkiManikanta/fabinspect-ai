# FabInspect AI demo user guide

Double-click `run_demo.bat` and open [FabInspect AI](http://localhost:8501). Keep the launcher window open while using the app. Stop it with Ctrl+C.

Start the same local app manually from the project root in PowerShell.

```powershell
& ./.venv/Scripts/python.exe -m streamlit run app.py --server.address localhost --server.port 8501 --server.maxUploadSize 10 --server.headless true --browser.gatherUsageStats false
```

Check [server health](http://localhost:8501/_stcore/health) if startup is slow. The first inspection loads the selected checkpoint. Later inspections reuse the loaded model.

- **Dashboard** shows saved validation metrics and the leading model.
- **Fabric inspection** accepts JPEG or PNG uploads and normal or defective validation samples. Pick a model and click **Inspect Fabric**. A valid score yields PASS or REJECT at its frozen threshold. HOLD indicates that an inspection could not produce a valid decision.
- **Defect localisation** runs PatchCore, PaDiM or Enhanced PatchCore and provides downloadable heatmaps and overlays plus candidate region boxes when available. Select Enhanced PatchCore and enable the frozen PatchCore option to compare both on one image. The maps are exploratory.
- **Model comparison** shows the frozen numerical results and generated evaluation figures.
- **Batch inspection** handles up to 16 validation or uploaded images sequentially. Download the per-image CSV after inspection.
- **Dataset and research** shows dataset counts, the development partitions and open research questions.

Inputs are limited to 10 MB and 12 megapixels per image. CNN and ResNet18 show uncalibrated classifier scores. Anomaly models show raw scores in their model-specific units. Enhanced PatchCore can also show its separate development-calibrated probability. ResNet18 remains the default inspection model. The demo runs locally on CPU and simulates inspection in software.
